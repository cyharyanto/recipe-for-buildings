"""Pictures of the sketch as somebody would see it. Blender (bpy), Cycles.

usage: python scene.py HOME.pickle PLACES.json ASSETS OUT.png SHOT [width] [samples]

The home, the water, the walls and the furniture come from the model. Plants, fish, light, neighbours, the coast and the sea are added for the picture.
"""

import json
import math
import os
import pickle
import random
import re
import sys

import bpy  # isort: skip
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC, PLACES, AS, OUT, SHOT = sys.argv[1:6]
WID, SPP = int(sys.argv[6]) if len(sys.argv) > 6 else 700, int(sys.argv[7]) if len(sys.argv) > 7 else 48
G = json.load(open(PLACES))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import photo  # noqa: E402 - it lies beside this file
import plants  # noqa: E402

HERE = sys.modules[__name__]
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc, col = bpy.context.scene, bpy.context.scene.collection
# eye, target, lens, exposure, tall by wide
SHOTS = {
    "air": ((13.0, -17.5, 47.0), (9.9, 33.5, -4.0), 38, 0.45, 1.42),
    "terraces": ((27.5, 53.5, 6.4), (11.2, 28.0, 0.1), 24, 0.45, 0.52),
    "garden": ((12.7, 49.0, 0.35), (10.2, 33.0, 0.70), 19, 0.75, 0.68),
    "court": ((10.3, 20.6, 1.05), (7.95, 29.0, 1.25), 19, 1.0, 0.72),
    "study": ((7.05, 31.75, 3.35), (9.5, 40.5, 2.55), 18, 0.85, 0.66),
    "stream": ((18.0, 20.02, 0.90), (18.0, 9.0, -1.05), 20, 1.10, 0.74),
    "pond": ((13.7, 48.7, 1.25), (17.0, 41.9, -2.35), 23, 0.75, 1.20),
    "table": ((15.45, 31.0, 0.30), (11.4, 41.5, -0.95), 20, 0.95, 0.66),
    "street": ((15.9, -8.2, 1.60), (9.6, 6.0, 1.70), 24, 0.6, 0.60),
}


HOURS = {  # sky, where its sun stands (0: over the stream side, 90: over the sea, -90: over the street), how bright, a sun of our own only where that sky has none, how much light the lamps give
    "early": ("qwantani_late_afternoon_puresky", 78, 0.9, None, 0.3),
    "morning": ("kloofendal_48d_partly_cloudy_puresky", 68, 0.9, None, 0.0),
    "visit": ("kloofendal_48d_partly_cloudy_puresky", 68, 0.9, None, 0.5),
    "noon": ("kloofendal_48d_partly_cloudy_puresky", 20, 0.9, None, 0.0),
    "late": ("qwantani_late_afternoon_puresky", -118, 0.9, None, 0.3),
    "dusk": ("qwantani_dusk_2_puresky", -100, 0.55, None, 1.0),
    "evening": ("qwantani_dusk_2_puresky", -100, 0.055, None, 1.6),  # half an hour later: the lamps carry the picture
    "sunset": ("belfast_sunset_puresky", -100, 0.8, None, 1.0),
}
PHOTOS = {  # eye, looks at, lens, exposure, tall by wide, hour, f-stop, what is sharp
    "photo-table": ((15.75, 30.75, 0.42), (12.6, 40.0, -0.20), 26, 0.0, 0.667, "late", 4.0, (13.7, 34.2, -0.5)),
    "photo-pool": ((12.9, 48.6, -0.62), (5.6, 39.0, 0.35), 24, 0.0, 0.62, "morning", 8.0, (6.5, 42.0, -1.0)),
    "photo-stream": ((17.55, 20.0, 1.05), (17.75, 32.0, -1.0), 24, 0.0, 1.25, "morning", 5.6, (18.0, 26.0, -1.0)),
    "photo-way": ((15.45, 9.3, 1.62), (15.9, 24.0, 0.2), 24, 0.0, 1.25, "morning", 5.6, (16.0, 15.0, 0.6)),
    "photo-pond": ((14.3, 48.3, -0.75), (16.3, 38.0, -1.55), 26, 0.0, 0.70, "morning", 5.6, (16.6, 42.5, -2.3)),
    "photo-gate": ((15.6, -6.2, 1.55), (12.4, 4.0, 1.30), 28, 0.0, 0.62, "late", 8.0, (13.0, 0.6, 1.3)),
    "photo-court": ((8.80, 16.15, 0.95), (8.70, 26.0, 0.35), 22, 0.0, 1.25, "noon", 8.0, (9.0, 22.0, 0.2)),
    "photo-study": ((8.9, 31.95, 3.25), (8.85, 45.0, 2.75), 24, 0.0, 0.667, "early", 4.0, (9.6, 34.4, 2.6)),
    "photo-living": ((10.55, 39.05, 0.05), (7.3, 33.2, -0.55), 20, 0.0, 0.667, "morning", 5.6, (8.0, 35.5, -0.7)),
    "photo-kitchen": ((10.35, 33.55, 0.22), (7.75, 29.7, -0.40), 20, 0.0, 0.70, "morning", 5.6, (8.8, 31.3, -0.4)),
    "photo-parents": ((5.05, 35.35, 0.00), (3.3, 39.6, -0.45), 20, 0.0, 0.70, "early", 5.6, (3.5, 38.0, -0.6)),
    "photo-bath": ((13.4, 27.2, 0.95), (11.2, 24.9, 0.2), 20, 0.0, 1.25, "morning", 8.0, (12.0, 26.0, 0.2)),
    "photo-reception": ((13.2, 14.6, 1.75), (7.2, 9.2, 0.85), 22, 0.0, 0.667, "late", 5.6, (9.5, 11.8, 0.7)),
    "photo-rooms": ((12.9, 48.6, -0.62), (5.6, 39.0, 0.35), 24, 0.0, 0.75, "visit", 16.0, (6.5, 42.0, -1.0)),
    "photo-bed": ((11.25, 25.05, 0.80), (14.9, 27.35, -0.05), 20, 0.0, 0.70, "morning", 5.6, (13.0, 26.8, 0.0)),
}
PHOTO = PHOTOS.get(SHOT)
BOOK = SHOT.startswith("book-")  # the pictures for the first pages of the drawings, those of one hour in one process: render/book.json
if BOOK:
    PHOTO = (*PHOTOS["photo-rooms"][:5], SHOT[5:], *PHOTOS["photo-rooms"][6:])
if PHOTO:
    SHOTS[SHOT] = PHOTO[:5]


def mat(name, color=None, tex=None, scale=1.0, rough=0.6, metal=0.0, mix=0.0, bump=0.4, emit=0.0, turn=None, flat=False):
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
            i.image, i.projection, i.projection_blend = bpy.data.images.load(f"{AS}/tex/{p}", check_existing=True), "FLAT" if flat else "BOX", 0.15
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


def leafy(name, color, vary=0.25):
    """Leaves let light through, and no two plants have the same green"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b, o = n["Principled BSDF"], n["Material Output"]
    inf, hs = n.new("ShaderNodeObjectInfo"), n.new("ShaderNodeHueSaturation")
    mr = n.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1 - vary, 1 + vary
    l.new(inf.outputs["Random"], mr.inputs["Value"])
    l.new(mr.outputs[0], hs.inputs["Value"])
    hs.inputs["Color"].default_value = (*color, 1)
    l.new(hs.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    t, x = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
    l.new(hs.outputs[0], t.inputs["Color"])
    x.inputs[0].default_value = 0.30
    l.new(b.outputs[0], x.inputs[1])
    l.new(t.outputs[0], x.inputs[2])
    l.new(x.outputs[0], o.inputs[0])
    return m


def liquid(name, tint, wave=6.0, strength=0.12, rough=0.02):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    g = m.node_tree
    g.nodes.clear()
    o, mx, tr, gl, fr = (
        g.nodes.new(k) for k in ("ShaderNodeOutputMaterial", "ShaderNodeMixShader", "ShaderNodeBsdfTransparent", "ShaderNodeBsdfGlossy", "ShaderNodeFresnel")
    )
    co, ns, bp = g.nodes.new("ShaderNodeTexCoord"), g.nodes.new("ShaderNodeTexNoise"), g.nodes.new("ShaderNodeBump")
    ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value, bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = (
        wave,
        3,
        strength,
        0.05,
    )
    g.links.new(co.outputs["Object"], ns.inputs["Vector"])
    g.links.new(ns.outputs[0], bp.inputs["Height"])
    for k in (gl, fr):
        g.links.new(bp.outputs[0], k.inputs["Normal"])
    gl.inputs["Roughness"].default_value, tr.inputs["Color"].default_value, fr.inputs["IOR"].default_value = rough, (*tint, 1), 1.33
    ge, inv, mu = g.nodes.new("ShaderNodeNewGeometry"), g.nodes.new("ShaderNodeMath"), g.nodes.new("ShaderNodeMath")  # only the outer face reflects
    inv.operation, inv.inputs[0].default_value, mu.operation = "SUBTRACT", 1.0, "MULTIPLY"
    g.links.new(ge.outputs["Backfacing"], inv.inputs[1])
    g.links.new(fr.outputs[0], mu.inputs[0])
    g.links.new(inv.outputs[0], mu.inputs[1])
    g.links.new(mu.outputs[0], mx.inputs[0])
    g.links.new(tr.outputs[0], mx.inputs[1])
    g.links.new(gl.outputs[0], mx.inputs[2])
    g.links.new(mx.outputs[0], o.inputs[0])
    return m


UP = (0, math.radians(90), 0)
M = {
    "Soil": mat("soil", (0.055, 0.050, 0.028), "grass_ground", 1.6, mix=0.55),
    "Grass": mat("lawn", (0.11, 0.17, 0.035), "grass_ground", 1.8, mix=0.72),
    "Gravel": mat("gravel", (0.44, 0.40, 0.33), "concrete_floor_02", 0.9, mix=0.4),
    "Paving": mat("paving", (0.56, 0.49, 0.38), "concrete_floor_02", 2.4, mix=0.6),
    "Floor": mat("floor", (0.52, 0.45, 0.35), "concrete_floor_02", 3.0, mix=0.7),
    "Stone": mat("pale stone", (0.66, 0.56, 0.41), "white_sandstone_bricks_03", 1.7, mix=0.45, bump=0.8),
    "Stone light": mat("worktop", (0.62, 0.57, 0.49), rough=0.35),
    "Rock": mat("rock", (0.27, 0.25, 0.19), "cliff_side", 2.2, mix=0.55, bump=0.9),
    "Pebbles": mat("pebbles", (0.30, 0.31, 0.27), "ganges_river_pebbles", 1.1, mix=0.35, bump=1.0),
    "Wall": mat("plaster", (0.74, 0.68, 0.58), "white_plaster_02", 2.2, mix=0.85, bump=0.12),  # more of it, and its trowel marks read as stains
    "Timber": mat("timber", (0.27, 0.145, 0.072), "oak_veneer_01", 1.3, mix=0.62, bump=0.25),
    "Timber light": mat("light timber", (0.44, 0.28, 0.155), "oak_veneer_01", 1.3, mix=0.5, bump=0.2),
    "Ceiling": mat("boards", (0.55, 0.36, 0.205), "wood_planks", 1.6, mix=0.55, bump=0.3),
    "Roof": mat("roof", (0.185, 0.19, 0.195), rough=0.42, metal=0.35),
    "Roof seam": mat("seam", (0.14, 0.145, 0.15), rough=0.42, metal=0.35),
    "Solar": mat("solar", (0.012, 0.016, 0.030), rough=0.12),
    "Boards": mat("boards outside", (0.33, 0.27, 0.21), "wood_planks", 1.35, mix=0.55),
    "Concrete": mat("concrete", (0.44, 0.43, 0.41), "concrete_floor_02", 2.0, mix=0.55),
    "Granite": mat("granite, honed", (0.36, 0.355, 0.34), rough=0.45),
    "Floor boards": mat("floor boards", (0.40, 0.25, 0.14), "wood_floor_deck", 1.4, mix=0.6, bump=0.2),
    "Steel": mat("brushed steel", (0.50, 0.50, 0.48), rough=0.34, metal=1.0),
    "Dark metal": mat("dark metal", (0.03, 0.03, 0.032), rough=0.4, metal=0.5),
    "Linen": mat("linen", (0.74, 0.68, 0.57), "rough_linen", 0.5, mix=0.6, bump=0.6),
    "Cushion": mat("cushion", (0.36, 0.27, 0.16), "rough_linen", 0.4, mix=0.7, bump=0.6),
    "Cane": mat("cane", (0.58, 0.40, 0.21), "rough_linen", 0.16, mix=0.7, bump=0.9),
    "Return pipe": mat("pipe", (0.05, 0.12, 0.25), rough=0.5),
    "White": mat("white", (0.80, 0.79, 0.76), rough=0.2),
    "Tile rough": mat("tile", (0.45, 0.42, 0.36), rough=0.6),
    "Car": mat("car", (0.30, 0.32, 0.33), rough=0.25, metal=0.3),
    "Pool tile": mat("pool tile", (0.06, 0.36, 0.42), rough=0.3),
    "Water": liquid("stream", (0.80, 0.80, 0.64), 0.9, 0.10),  # clear, with a breath of brown, as water that has run over leaves
    "Pool water": liquid("pool", (0.76, 0.91, 0.87), 3.0, 0.10),
    "Glass": liquid("glass", (0.93, 0.96, 0.95), 0.01, 0.0, 0.01),
}
ON = HOURS[PHOTO[5]][4] if PHOTO else 1.0  # by day the lamps are off
DARK, AGED = mat("matt dark steel", (0.055, 0.056, 0.055), rough=0.55, metal=0.4), mat("aged bronze", (0.20, 0.145, 0.085), rough=0.45, metal=0.9)
M |= {
    "Gutter steel": M["Roof"],
    "Drain line": M["Wall"],  # its blue is a code in the model; where a hand's width shows below a cooling unit, it is painted as the wall
    "Bronze green": mat("steel, coated like old bronze", (0.066, 0.062, 0.043), rough=0.62, metal=0.2),
    "Grate": DARK,
    "Bronze": AGED,
    "Brass": AGED,
    "Plate": mat("switches, the colour of the wall", (0.60, 0.575, 0.52), rough=0.5),
    "Concrete pit": M["Concrete"],
    "Stone channel": M["Rock"],
    "Shade": photo.glowing("woven shade", (0.80, 0.60, 0.38), 0.9 * ON),
    "Lamp warm": photo.glowing("lamp", (1.0, 0.70, 0.42) if ON else (0.62, 0.60, 0.55), 9.0 * ON),
    "Lamp amber": photo.glowing("amber lamp", (1.0, 0.56, 0.24) if ON else (0.62, 0.58, 0.50), 2.2 * ON),
}


class Known(dict):
    def __missing__(s, name):
        """What nobody sees in a picture, such as a pipe, takes the colour of the model"""
        c = json.load(open(G["model"]))["materials"].get(name)
        if c is None:
            raise SystemExit(f"scene.py: the model has a material {name!r} that has no colour. Give it one in the module that uses it.")
        s[name] = mat(name, [(q / 255) ** 2.2 for q in c[:3]], rough=0.6)
        return s[name]


M = Known(M)
foam = mat("foam", (0.86, 0.92, 0.93), rough=0.5)
foam.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.72
falling = mat("falling water", (0.80, 0.90, 0.92), rough=0.15)  # threads of water, and one sees through between them
_n, _l = falling.node_tree.nodes, falling.node_tree.links
_c, _p, _s, _r = (_n.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeMapRange"))
_p.inputs["Scale"].default_value, _s.inputs["Scale"].default_value, _s.inputs["Detail"].default_value = (22, 22, 1.4), 1.0, 5
_r.inputs["From Min"].default_value, _r.inputs["From Max"].default_value, _r.inputs["To Min"].default_value, _r.inputs["To Max"].default_value = (
    0.36,
    0.66,
    0.06,
    0.85,
)
_l.new(_c.outputs["Object"], _p.inputs[0])
_l.new(_p.outputs[0], _s.inputs["Vector"])
_l.new(_s.outputs[0], _r.inputs[0])
_l.new(_r.outputs[0], _n["Principled BSDF"].inputs["Alpha"])
M["Falling water"] = falling


def veil():
    """Water as it falls: a clear skin with fine white streaks along the way it falls, and open where the skin has torn"""
    m = mat("veil of water", (0.82, 0.89, 0.92), rough=0.12)
    n, link = m.node_tree.nodes, m.node_tree.links.new
    place, total = n.new("ShaderNodeTexCoord"), None
    for scale, detail, part in (((150, 0, 3.0), 3, 0.62), ((19, 0, 1.1), 2, 0.55)):  # streaks as thin as a straw, in strands as wide as a hand
        turn, noise, by = n.new("ShaderNodeMapping"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMath")
        turn.inputs["Scale"].default_value, noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, 1.0, detail
        by.operation, by.inputs[1].default_value = "MULTIPLY", part
        link(place.outputs["Object"], turn.inputs[0])
        link(turn.outputs[0], noise.inputs["Vector"])
        link(noise.outputs[0], by.inputs[0])
        if total:
            add = n.new("ShaderNodeMath")
            link(total.outputs[0], add.inputs[0])
            link(by.outputs[0], add.inputs[1])
            by = add
        total = by
    seen = n.new("ShaderNodeMapRange")
    for k, v in (("From Min", 0.53), ("From Max", 0.80), ("To Min", 0.03), ("To Max", 0.62)):
        seen.inputs[k].default_value = v
    link(total.outputs[0], seen.inputs[0])
    link(seen.outputs[0], n["Principled BSDF"].inputs["Alpha"])
    return m


DROP = mat("drops and foam", (0.78, 0.84, 0.86), rough=0.12)
DROP.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.55
GREEN, DEEPGREEN, LIME, YOUNG = (
    leafy("leaf", (0.075, 0.165, 0.028)),
    leafy("deep leaf", (0.035, 0.095, 0.022)),
    leafy("lime leaf", (0.17, 0.27, 0.04)),
    leafy("palm leaf", (0.10, 0.19, 0.03)),
)
BLUE = leafy("lily", (0.30, 0.36, 0.78), 0.1)  # the giant water lily of northern Queensland flowers blue
OLIVE = leafy("coast leaf", (0.095, 0.135, 0.035), 0.35)
RED, BARK, PETAL = leafy("red leaf", (0.36, 0.022, 0.03), 0.3), mat("bark", (0.22, 0.18, 0.14), rough=0.9), leafy("petal", (0.86, 0.82, 0.68), 0.08)
TILES, SAND = (
    mat("roof of the neighbours", (0.21, 0.20, 0.185), rough=0.6),
    mat("sand", (0.62, 0.50, 0.33), "coast_sand_01", 5, mix=0.5),
)
RENDER = mat("render of the neighbours", (0.40, 0.375, 0.325), "white_plaster_02", 2.4, mix=0.7, bump=0.4)
FIELD, ROAD = mat("field", (0.13, 0.17, 0.045), "grass_ground", 5, mix=0.6), mat("road", (0.13, 0.13, 0.135), "asphalt_02", 3, mix=0.35)
BEDSTONES = mat(
    "pebbles of a bed", (0.30, 0.31, 0.27), "ganges_river_pebbles", 1.1, mix=0.35, bump=1.0, flat=True
)  # laid from above: on a slope they are not drawn out
DARKBED = mat("bed of the pond", (0.035, 0.060, 0.045), rough=0.8)  # dark, so that one sees the fish and the sky, and not the floor
LAMP = mat("lamp", (1, 0.72, 0.42), emit=9)


def tones(m, other, scale):
    """Large patches of another tone"""
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    old = b.inputs["Base Color"].links[0].from_socket
    co, ns, x, cr = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMix"), n.new("ShaderNodeValToRGB")
    ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value = scale, 6
    cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = 0.42, 0.62
    l.new(co.outputs["Object"], ns.inputs["Vector"])
    l.new(ns.outputs[0], cr.inputs[0])
    x.data_type = "RGBA"
    l.new(cr.outputs[0], x.inputs["Factor"])
    l.new(old, x.inputs[6])
    x.inputs[7].default_value = (*other, 1)
    l.new(x.outputs[2], b.inputs["Base Color"])


tones(FIELD, (0.235, 0.235, 0.075), 0.09)
GLASSWARE = photo.glass_ware()
if PHOTO:
    photo.materials(HERE)


# ---- the model
def read(path):
    """Every solid that can be seen, as places.py wrote it: name, tag, material, and a mesh whose flat faces are whole again"""
    got = []
    with open(path, "rb") as file:
        solids = pickle.load(file)  # noqa: S301 - written by places.py a moment ago
    for part, tag, material, v, f in solids:
        b = bmesh.new()
        if re.search(r"cover|grate", part, re.I) and np.ptp(v[:, 2]) < 0.03:
            v = v + (0, 0, 0.0015)  # flush with the floor in the design. Two faces in one plane come out black
        vs = [b.verts.new(q) for q in v.tolist()]
        for t in f.tolist():
            if len({*t}) == 3 and not b.faces.get([vs[k] for k in t]):
                b.faces.new([vs[k] for k in t])
        bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5)
        bmesh.ops.dissolve_limit(b, angle_limit=0.002, verts=b.verts, edges=b.edges)
        me = bpy.data.meshes.new(part)
        turned = any(len(q.verts) > 9 and q.is_valid and all(abs(math.pi - k.calc_angle()) < 0.7 for k in q.loops) for q in b.faces)
        if "bowl" in part:  # a rim with a hole in it is no single face
            bmesh.ops.triangulate(b, faces=[q for q in b.faces if len(q.verts) > 4])
        b.to_mesh(me)
        b.free()
        if turned:  # a tank, a pipe, a pole: round in the shop, drawn with a few sides here
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            me.set_sharp_from_angle(angle=0.7)
        got.append((part, tag, material, me))
    return got


verts, faces, owner, STONES = [], [], [], {}
FALLS = []  # x, x, y, foot, lip
INSIDE = {"Boards": "Lining boards", "Stone": "Wall inside"}
MOSS = mat("moss", (0.085, 0.125, 0.022), "grass_ground", 0.7, mix=0.75, bump=1.0)
for part, tag, material, me in read(SRC):
    if SHOT in ("book-dusk", "book-evening", "book-sunset") and re.match(r"Umbrella at the pool, (pole|canvas)", part):
        continue  # it is stowed in the evening: its pole stands loose in a sleeve in the ground
    if SHOT == "terraces" and part == "Garden wall, right":
        continue  # left out, so that one sees the stream; so are the neighbours on that side
    if PHOTO and (
        tag.startswith("09")
        and photo.replaced(part)
        or part.startswith("Curtain ")
        and part[8:].isdigit()
        or tag.startswith("31")
        and material == "Shade"
        and photo.PENDANT.search(part)
    ):
        continue  # a scanned one stands in its place
    if PHOTO:
        photo.grain(me)
    if part.startswith("Stone ") and part.split()[1].isdigit():
        STONES.setdefault(int(part.split()[1]), []).append(np.array([v.co for v in me.vertices]))
        k = len(verts)  # it stays in the way of plants
        verts += [v.co.copy() for v in me.vertices]
        for f in me.polygons:
            faces.append([k + i for i in f.vertices])
            owner.append((part, "Boulder"))
        continue
    if part.startswith("Fall "):  # the model says where water falls and how wide; see threads()
        xs, ys, zs = ([v.co[i] for v in me.vertices] for i in range(3))
        FALLS.append((min(xs), max(xs), min(ys), min(zs) + 0.02, max(zs)))
        continue
    if part.startswith(("Shelf of pool", "Bed of pool")):
        continue  # the shelves are built in steps, and pebbles lie on them as a slope: see bottom(). The stone of a fall stays: one sees it through the water
    o = bpy.data.objects.new(part, me)
    o["built"] = True  # and not grown: a name is no proof, Blender shortens it
    me.materials.clear()
    in_the_deck = part.startswith(("Cover of the pond room", "Lid over the spindle"))  # what lies flush in its boards has weathered with them
    if PHOTO and material == "Timber" and (in_the_deck or tag[:2] in ("02", "04", "05", "07", "08")):
        material = "Timber outside"  # sun and rain have been at it for some years
    if PHOTO and material == "Wall" and tag[:2] == "08":  # the garden walls in the tone of the house: beside a path a white wall blinds
        material = "Wall outside"
    if PHOTO and material == "Timber" and tag[:2] == "14":
        material = "Rafter"
    if PHOTO and material in ("Pipe pond", "Pipe pool"):
        material = "Dark metal"  # a drawing gives each kind of pipe a colour of its own; the ones that lie in water are black
    me.materials.append(MOSS if not PHOTO and part.startswith(("Bank", "Bed before the chamber")) else M[material])
    if PHOTO and material in INSIDE and tag[:2] == "03":  # outside the weather works on it; inside the room it is painted or limewashed
        me.materials.append(M[INSIDE[material]])
        inner = [q for n, q in G["rooms"].items() if n not in ("Balcony", "Dining, half outside")]
        for f in me.polygons:
            p = f.center + 0.06 * f.normal
            if any(x0 < p.x < x1 and y0 < p.y < y1 and z - 0.1 < p.z < z + 3.0 for x0, x1, y0, y1, z in inner):
                f.material_index = 1
    col.objects.link(o)
    if tag[:2] in ("05", "09", "04") and material not in ("Glass",):
        d = o.modifiers.new("edge", "BEVEL")
        d.width, d.segments, d.limit_method = (0.03 if material in ("Linen", "Cushion") else 0.004), 3 if material in ("Linen", "Cushion") else 1, "ANGLE"
    if tag[:2] in ("01", "02", "03", "04", "05", "07", "08", "09", "11", "40") or part.startswith("Cord of "):  # what a plant can stand on or a lamp hang from
        k = len(verts)
        verts += [v.co.copy() for v in me.vertices]
        for f in me.polygons:
            faces.append([k + i for i in f.vertices])
            owner.append((part, material))
tree = BVHTree.FromPolygons(verts, faces)


def under(x, y):
    """What one steps on here: (part, material, height)"""
    p, _, i, _ = tree.ray_cast(Vector((x, y, 30)), Vector((0, 0, -1)))
    while p and owner[i][0].startswith("Umbrella"):  # one walks below it
        p, _, i, _ = tree.ray_cast(p - Vector((0, 0, 0.01)), Vector((0, 0, -1)))
    return (*owner[i], p.z) if p else (None, None, None)


# ---- plants that are made here
def mesh(name, v, f, mats, which=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    for m in mats:
        me.materials.append(m)
    if which:
        me.polygons.foreach_set("material_index", which)
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    me.update()
    return me


class Clay:
    def __init__(s):
        s.v, s.f, s.w = [], [], []

    def tube(s, pts, radii, m=0, n=7):
        k0 = len(s.v)
        for i, (p, r) in enumerate(zip(pts, radii)):
            d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
            a = d.cross(Vector((0.3, 0.9, 0.1))).normalized()
            b = d.cross(a)
            s.v += [tuple(Vector(p) + r * (math.cos(6.283 * j / n) * a + math.sin(6.283 * j / n) * b)) for j in range(n)]
        for i in range(len(pts) - 1):
            for j in range(n):
                s.f.append([k0 + i * n + j, k0 + i * n + (j + 1) % n, k0 + (i + 1) * n + (j + 1) % n, k0 + (i + 1) * n + j])
                s.w.append(m)

    def blade(s, base, way, length, wide, droop=0.5, m=1, n=6, fold=0.25, rise=0.5):
        """A leaf that goes out along `way`, rises and droops"""
        way = Vector(way).normalized()
        flat = Vector((way.x, way.y, 0)).normalized() if abs(way.z) < 0.999 else Vector((1, 0, 0))
        across = flat.cross(Vector((0, 0, 1)))
        k0 = len(s.v)
        for i in range(n + 1):
            t = i / n
            c = Vector(base) + way * length * t * (1 - 0.15 * t) + Vector((0, 0, rise * length * t - (rise + droop) * length * t * t))
            w = wide * math.sin(math.pi * min(1, 0.06 + t * 0.94)) ** 0.7 / 2
            s.v += [tuple(c - across * w + Vector((0, 0, fold * w))), tuple(c), tuple(c + across * w + Vector((0, 0, fold * w)))]
        for i in range(n):
            a = k0 + 3 * i
            s.f += [[a, a + 1, a + 4, a + 3], [a + 1, a + 2, a + 5, a + 4]]
            s.w += [m, m]


def put(me, x, y, z, s=1.0, turn=None):
    o = bpy.data.objects.new(me.name, me)
    o.location, o.scale, o.rotation_euler = (x, y, z), (s,) * 3, (0, 0, random.uniform(0, 6.28) if turn is None else turn)
    col.objects.link(o)
    return o


LIB = {}


def lib(n, detail="LOD0"):
    if (n, detail) not in LIB:
        with bpy.data.libraries.load(f"{AS}/assets/{n}/{n}.blend", link=False) as (a, b):
            b.objects, b.materials = a.objects, a.materials
        obs = [o for o in b.objects if o and o.type == "MESH" and "geo" not in o.name and "_dirt" not in o.name]
        for o in obs:  # some files leave the material out: it is the one with the longest part of the name in common
            if not o.data.materials or None in list(o.data.materials):
                fits = max((m for m in b.materials if m), key=lambda m: len(os.path.commonprefix([m.name, o.name])) - len(m.name) / 100, default=None)
                o.data.materials.clear()
                o.data.materials.append(fits)
        want = [o for o in obs if detail in o.name] or [o for o in obs if "LOD" not in o.name] or obs
        LIB[n, detail] = want
    return LIB[n, detail]


def grey(m):
    """The same rough stone, with less of its colour"""
    g = m.node_tree
    b = next((q for q in g.nodes if q.type == "BSDF_PRINCIPLED"), None)
    if b and b.inputs["Base Color"].links and "grey" not in m:
        old = b.inputs["Base Color"].links[0].from_socket
        h = g.nodes.new("ShaderNodeHueSaturation")
        h.inputs["Saturation"].default_value, h.inputs["Value"].default_value = 0.30, 0.62 if "boulder_01" not in m.name else 0.80
        g.links.new(old, h.inputs["Color"])
        g.links.new(h.outputs[0], b.inputs["Base Color"])
        m["grey"] = True


def one(n, x, y, z, h, turn=None, k=None, detail="LOD1"):
    """One plant of a library file that holds several, this high"""
    obs = lib(n, detail)
    o = random.choice(obs) if k is None else obs[k % len(obs)]
    b = np.array([v[:] for v in o.bound_box])
    s = h / max(1e-3, b[:, 2].max() - b[:, 2].min())
    turn = random.uniform(0, 6.28) if turn is None else turn
    c = (b.min(0) + b.max(0)) / 2
    r = Matrix.Rotation(turn, 3, "Z") @ Vector((c[0] * s, c[1] * s, 0))
    q = bpy.data.objects.new(n, o.data)
    q.scale, q.rotation_euler, q.location = (s,) * 3, (0, 0, turn), (x - r.x, y - r.y, z - b[:, 2].min() * s)
    col.objects.link(q)


def stone(n, x, y, z, long, turn, high=None, wide=None):
    """A stone as long, as wide and as high as this, turned so that its long side lies that way"""
    o = lib(n, "LOD2" if SHOT == "air" else "LOD1")[0]
    for m in o.data.materials:
        grey(m)
    b = np.array([v[:] for v in o.bound_box])
    span, c = b.max(0) - b.min(0), (b.min(0) + b.max(0)) / 2
    s = np.array([long / span[0], (wide or long * span[1] / span[0]) / span[1], (high or long * span[2] / span[0]) / span[2]])
    q = bpy.data.objects.new("stone", o.data)
    r = Matrix.Rotation(turn, 3, "Z") @ Vector((c[0] * s[0], c[1] * s[1], 0))
    q.scale, q.rotation_euler, q.location = s, (0, 0, turn), (x - r.x, y - r.y, z - b[:, 2].min() * s[2])
    col.objects.link(q)


def whole_at(n, frame, h, detail="LOD0"):
    """The same, in any position: a hat on its peg"""
    obs = lib(n, detail)
    pts = np.array([(o.matrix_basis @ Vector(v))[:] for o in obs for v in o.bound_box])
    s = h / (pts[:, 2].max() - pts[:, 2].min())
    c = (pts.min(0) + pts.max(0)) / 2
    out = []
    for o in obs:
        q = bpy.data.objects.new(n, o.data)
        q.matrix_world = frame @ Matrix.Scale(s, 4) @ Matrix.Translation((-c[0], -c[1], -pts[:, 2].min())) @ o.matrix_basis
        out.append(q)
    return out


def whole(n, x, y, z, h, turn=None, detail="LOD1"):
    """A tree whose trunk and leaves are separate objects"""
    obs = lib(n, detail)
    pts = np.array([(o.matrix_basis @ Vector(v))[:] for o in obs for v in o.bound_box])
    s = h / (pts[:, 2].max() - pts[:, 2].min())
    m = Matrix.Translation((x, y, z - pts[:, 2].min() * s)) @ Matrix.Rotation(random.uniform(0, 6.28) if turn is None else turn, 4, "Z") @ Matrix.Scale(s, 4)
    for o in obs:
        q = bpy.data.objects.new(n, o.data)
        col.objects.link(q)
        q.matrix_world = m @ o.matrix_basis


kinds = lambda k: [me for me, _ in plants.grow(k)]  # the same plants stand at the neighbours and along the coast
PALMS, BUSH, FRANGI = (kinds("palm") * 2)[:4], kinds("hedge"), kinds("frangipani")
BROAD = dict(banana=kinds("fan palm"), heliconia=kinds("ginger"), ti=kinds("cordyline"), rosette=kinds("mat rush"), alocasia=kinds("weevil lily"))
WIDE, DEEP = G["plot"]
land = lambda y: np.interp(y, [-60, 0, DEEP, DEEP + 85, DEEP + 100, DEEP + 130], [0.0, 0.0, G["land_back"], G["sea"] + 1.1, G["sea"], G["sea"] - 1.6])


def surface(name, x0, x1, y0, y1, nx, ny, z, m):
    v = [(x, y, z(x, y)) for y in np.linspace(y0, y1, ny + 1) for x in np.linspace(x0, x1, nx + 1)]
    f = [[j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i] for j in range(ny) for i in range(nx)]
    o = bpy.data.objects.new(name, mesh(name, v, f, [m]))
    col.objects.link(o)
    return o


def cube(name, x0, x1, y0, y1, z0, z1, m):
    v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    col.objects.link(o)


# ---- around the plot
def neighbour(x, y, w, d, h):
    z = float(land(y + d / 2)) + 0.1
    cube("neighbour", x, x + w, y, y + d, z - 1.5, z + h, RENDER)
    e = 0.7
    v = [(x - e, y - e, z + h), (x + w + e, y - e, z + h), (x + w + e, y + d + e, z + h), (x - e, y + d + e, z + h)]
    k = min(w, d) / 2 + e
    v += [(x + w / 2, y - e + k, z + h + k * 0.55), (x + w / 2, y + d + e - k, z + h + k * 0.55)]
    o = bpy.data.objects.new("neighbour roof", mesh("neighbour roof", v, [[0, 1, 4], [1, 2, 5, 4], [2, 3, 5], [3, 0, 4, 5]], [TILES]))
    o.data.polygons.foreach_set("use_smooth", [False] * 4)
    col.objects.link(o)
    for yy in np.arange(y + 1.2, y + d - 1.6, 2.6):
        for xx in (x - 0.02, x + w - 0.03):
            cube("neighbour window", xx, xx + 0.05, yy, yy + 1.2, z + 0.9, z + 2.2, M["Dark metal"])


def around():
    away = lambda x, y: 0.12 * math.sin(x * 0.21) * math.sin(y * 0.17) if not (-0.5 < x < WIDE + 0.5 and -2 < y < DEEP + 1) else 0.0
    for a, b in ((-420, 0.0), (WIDE, 440)):
        surface("land", a, b, 0, DEEP, 60, 25, lambda x, y: float(land(y)) - 0.06 + away(x, y), FIELD)
    surface("land behind the wall", 0, WIDE, G["edge"], DEEP, 4, 2, lambda x, y: float(land(y)) - 0.02, M["Soil"])
    surface("coast", -420, 440, DEEP, DEEP + 84, 160, 40, lambda x, y: float(land(y)) - 0.03 + 2.2 * away(x, y), FIELD)
    surface("beach", -420, 440, DEEP + 83, DEEP + 130, 160, 16, lambda x, y: float(land(y)) - 0.02, SAND)
    m = bpy.data.materials.new("sea")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.09
    co, sp, ramp, w1, bump, mr = (
        n.new("ShaderNodeTexCoord"),
        n.new("ShaderNodeSeparateXYZ"),
        n.new("ShaderNodeValToRGB"),
        n.new("ShaderNodeTexNoise"),
        n.new("ShaderNodeBump"),
        n.new("ShaderNodeMapRange"),
    )
    l.new(co.outputs["Object"], sp.inputs[0])
    l.new(sp.outputs["Y"], mr.inputs["Value"])
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = DEEP + 98, DEEP + 420
    l.new(mr.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].color, e[1].color = (0.20, 0.52, 0.50, 1), (0.010, 0.075, 0.16, 1)
    q = e.new(0.16)
    q.color = (0.035, 0.27, 0.34, 1)
    l.new(ramp.outputs[0], b.inputs["Base Color"])
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.05, 0.22, 1)
    l.new(co.outputs["Object"], mp.inputs[0])
    l.new(mp.outputs[0], w1.inputs["Vector"])
    w1.inputs["Detail"].default_value, w1.inputs["Scale"].default_value = 9, 2.0
    l.new(w1.outputs[0], bump.inputs["Height"])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.6, 0.8
    l.new(bump.outputs[0], b.inputs["Normal"])
    surface("sea", -5000, 5000, DEEP + 99.5, 9000, 2, 2, lambda x, y: G["sea"], m)
    for k, (y, t) in enumerate(((101.5, 1.0), (108, 1.6), (119, 1.2), (134, 0.8))):  # waves that break
        xs = np.linspace(-420, 440, 400)
        c = [DEEP + y + 1.3 * math.sin(x * 0.045 + k) + 0.8 * math.sin(x * 0.13 + 2 * k) for x in xs]
        half = [max(0.03, t * (0.55 + 0.6 * math.sin(x * 0.06 + 3 * k) + 0.35 * math.sin(x * 0.31 + k))) for x in xs]
        v = [(x, a - h, G["sea"] + 0.05) for x, a, h in zip(xs, c, half)] + [(x, a + h, G["sea"] + 0.12) for x, a, h in zip(xs, c, half)]
        n_ = len(xs)
        col.objects.link(bpy.data.objects.new("foam", mesh("foam", v, [[i, i + 1, n_ + i + 1, n_ + i] for i in range(n_ - 1)], [foam])))
    # the street
    surface("road", -420, 440, -8.6, -2.6, 2, 2, lambda x, y: -0.12, ROAD)
    surface("verge", -420, 440, -2.6, 0, 2, 2, lambda x, y: -0.03, M["Grass"])
    surface("far verge", -420, 440, -60, -8.6, 2, 2, lambda x, y: -0.03, M["Grass"])
    for y in (-2.75, -8.6):
        cube("kerb", -420, 440, y, y + 0.15, -0.2, -0.01, M["Paving"])
    cube("way over the verge", *G["car_gate"], -2.6, 0.02, -0.2, 0.0, M["Paving"])
    cube("way to the gate", *G["gate"], -2.6, 0.02, -0.2, 0.0, M["Paving"])
    for q in (
        (-15, 5, 10, 12, 3.2),
        (-16, 24, 11, 13, 5.8),
        (25, 4, 10, 11, 3.2),
        (25.5, 20, 11, 12, 5.6),
        (24.5, 37, 10, 10, 3.0),
        (-40, 8, 12, 14, 3.4),
        (50, 10, 12, 14, 3.4),
        (-44, 28, 12, 12, 3.2),
        (52, 32, 12, 12, 3.2),
    ):
        if SHOT != "terraces" or q[0] < 10:
            neighbour(*q)
    far = SHOT in ("air", "table", "terraces", "study")
    for _ in range(0 if PHOTO else 3800 if far else 700):  # the coast that belongs to everybody
        x, y = random.uniform(-110, 130), DEEP + 1.5 + random.random() ** 0.85 * 81
        d = math.sin(x * 0.055 + 1) + math.sin(y * 0.11 + x * 0.03) + random.gauss(0, 0.45)
        if d < 0.35 or (abs(x - 8) < 13 and y < DEEP + 45 and random.random() < 0.85):
            continue
        put(random.choice(BUSH[1:]), x, y, float(land(y)) - 0.1, random.uniform(0.9, 2.3))
    for _ in range(0 if PHOTO else 420 if far else 60):
        x, y = random.uniform(-90, 110), DEEP + 2 + random.random() * 78
        put(random.choice(BROAD["rosette"]), x, y, float(land(y)), random.uniform(0.9, 1.9))
    for k in range(40 if far else 10):
        x, y = random.uniform(-100, 120), DEEP + random.uniform(6, 80)
        if abs(x - 9) > 14:
            put(PALMS[k % 4], x, y, float(land(y)), random.uniform(0.6, 0.95))
    for k in range(34 if far else 10):
        x, y = random.uniform(-100, 120), DEEP + random.uniform(4, 66)
        if abs(x - 9) > 17:
            whole("tree_small_02", x, y, float(land(y)), random.uniform(3.5, 6), detail="LOD1")
    for x, y, h in (
        (-4, 47, 5.5),
        (-9, 40, 8),
        (24.5, 49.5, 6),
        (30, 34, 8),
        (-3.4, 20.8, 6),
        (23.6, 17, 6.4),
        (-20, 20, 9),
        (39, 18, 9),
        (-5, 1.5, 5),
        (-24, 2, 6),
        (40, 1.5, 6),
        (23.8, 2.5, 5),
        (-30, 46, 8),
        (44, 48, 9),
    ):
        if SHOT == "terraces" and x > 10:
            continue
        whole("tree_small_02", x, y, float(land(y)), h, detail="LOD1")
    for k, (x, y, h) in enumerate(
        ((-2.9, 40.5, 6.2), (-3.3, 46.4, 5.2), (22.9, 39.5, 6.4), (23.4, 46.8, 5.0), (-3.1, 29.0, 7.0), (22.7, 24.6, 6.8), (22.9, 9.5, 6.5))
    ):
        if PHOTO:  # old trees between the houses
            whole(f"island_tree_0{k % 3 + 1}", x, y, float(land(y)), h, 1.7 * k, "LOD1")
    for k, (x, y, s) in enumerate(
        ((-4.2, 12.5, 0.9), (-3.8, 33, 1.0), (22.8, 28, 0.95), (24, 12, 0.8), (-3.2, 43, 0.85), (37, 30, 1.0), (-19, 37, 1.0), (23.4, 44, 0.8))
    ):
        if SHOT == "terraces" and x > 10:
            continue
        put(PALMS[k % 4], x, y, float(land(y)), s)
    for _ in range(760):  # hedges and shrubs of the neighbours
        x = random.choice((random.uniform(-3.4, -0.6), random.uniform(WIDE + 0.6, WIDE + 3.6)))
        y = random.uniform(1, 50)
        if y > 40:
            x += 1.5 if x > 10 else -1.5  # their leaves stay on their side of the wall
        if SHOT == "terraces" and x > 10:
            continue
        if random.random() < 0.75:
            o = put(random.choice(BUSH), x, y, float(land(y)) - 0.05, random.uniform(0.9, 1.9))
        else:
            o = put(random.choice(BROAD[random.choice(("banana", "heliconia", "ti", "alocasia"))]), x, y, float(land(y)), random.uniform(0.8, 1.3))
        wide = o.scale.x * max(math.hypot(q[0], q[1]) for q in o.bound_box)  # however it is turned
        o.location.x = max(x, WIDE + 0.05 + wide) if x > 10 else min(x, -0.05 - wide)  # no leaf comes through the wall
    if SHOT == "terraces":  # low green instead of the neighbours, so that the stream is seen
        for _ in range(900):
            x, y = 21 + random.random() ** 1.3 * 45, random.uniform(-1, 47)
            if x > 25.5 and y > 40:
                continue
            put(random.choice(BUSH), x, y, float(land(y)) - 0.15, random.uniform(0.5, 1.1) if x < 27 else random.uniform(0.8, 1.9))
        for _ in range(130):
            x, y = random.uniform(21, 40), random.uniform(0, 42)
            put(random.choice(BROAD[random.choice(("ti", "heliconia", "alocasia", "rosette"))]), x, y, float(land(y)), random.uniform(0.6, 1.0))
        for x, y, s_ in ((23.5, 3, 0.75), (27, 9, 0.85), (33, 5, 0.9), (38, 16, 0.95), (44, 8, 1.0), (30, 20, 0.8)):
            put(PALMS[int(x) % 4], x, y, float(land(y)), s_)
        for x, y, h in ((29, -13, 8), (38, -14, 9), (47, -12, 8), (20, -13, 7), (11, -14, 8), (2, -13, 7), (58, -10, 9)):
            whole("tree_small_02", x, y, 0, h, detail="LOD1")
    if SHOT in ("street", "air"):
        for x in (-7.5, 0.3, 9.4, 15.8, 22, 30):
            put(FRANGI[int(x) % 3], x, -1.3, -0.03, 0.72)
        for k in range(16):
            put(random.choice(BUSH), random.uniform(-60, 80), random.uniform(-16, -10.5), -0.05, random.uniform(0.8, 1.5))


# ---- inside the walls
def near_the_step(x, y):
    """Where one steps to the water, the bank stays free"""
    return 13.4 < x < 14.25 and 43.9 < y < 45.0


def bottom():
    """Pebbles from the bank down to the deep part, as they lie on the shelves; and a flat stone over which each fall runs"""
    step = 0.07
    for line, steps, (y0, y1, level) in zip(G["outlines"], G["depths"], G["pools"]):
        q = np.array(line)
        a, b = q, np.roll(q, -1, 0)
        xs, ys = np.arange(q[:, 0].min() - 0.2, q[:, 0].max() + 0.2, step), np.arange(q[:, 1].min() - 0.1, q[:, 1].max() + 0.1, step)
        X, Y = np.meshgrid(xs, ys)
        p = np.stack([X.ravel(), Y.ravel()], 1)[:, None]
        d = b - a
        s = np.clip(((p - a) * d).sum(2) / np.maximum((d * d).sum(1), 1e-9), 0, 1)
        far = np.sqrt((((a + s[..., None] * d) - p) ** 2).sum(2)).min(1)
        cross = (a[:, 1] > p[..., 1]) != (b[:, 1] > p[..., 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            hit = cross & (p[..., 0] < (b[:, 0] - a[:, 0]) * (p[..., 1] - a[:, 1]) / (b[:, 1] - a[:, 1]) + a[:, 0])
        inside = hit.sum(1) % 2 == 1
        inset, down = (
            [0.0, *(0.5 * (u + v) for (u, _), (v, _) in zip(steps, steps[1:])), steps[-1][0] + 0.35],
            [0.06, *(v for _, v in steps[:-1]), steps[-1][1]],
        )
        z = level - np.where(inside, np.interp(far, inset, down), 0.06 - np.minimum(far, 0.2) * 0.2)
        z += 0.012 * np.sin(p[:, 0, 0] * 9) * np.sin(p[:, 0, 1] * 7)
        w, n = len(xs), len(ys)
        keep = (inside | (far < 0.16)).reshape(n, w)
        f = [
            [j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i]
            for j in range(n - 1)
            for i in range(w - 1)
            if keep[j, i] and keep[j, i + 1] and keep[j + 1, i] and keep[j + 1, i + 1]
        ]
        o = bpy.data.objects.new("bottom", mesh("bottom", [(float(u), float(v), float(c)) for (u, v), c in zip(p[:, 0], z)], f, [BEDSTONES]))
        col.objects.link(o)
    for k, (x, y, level, wide) in enumerate(G["falls"]):
        stone("namaqualand_boulder_02", x, y + 0.02, level - 0.42, wide + 0.55, 0.06 * (-1) ** k, 0.425, 0.42)


def in_a_room(o):
    """Does any leaf of this plant hang inside the walls of a closed room?"""
    if o.data.name not in LEAVES:
        v = np.empty(3 * len(o.data.vertices), np.float32)
        o.data.vertices.foreach_get("co", v)
        LEAVES[o.data.name] = v.reshape(-1, 3)[:: max(1, len(v) // 9000)]
    m = np.array(Matrix.LocRotScale(o.location, o.rotation_euler, o.scale))
    p = LEAVES[o.data.name] @ m[:3, :3].T + m[:3, 3]
    for name, (x0, x1, y0, y1, z) in G["rooms"].items():
        if name not in ("Balcony", "Dining, half outside") and ((p > (x0 - 0.02, y0 - 0.02, z)) & (p < (x1 + 0.02, y1 + 0.02, z + 2.66))).all(1).any():
            return True
    return False


LEAVES = {}


def outside_only():
    """The hedges, the trees of the neighbours and whatever else grows: a plant with a leaf in a closed room is taken away"""
    bpy.context.view_layer.update()
    rooms_ = [q for n, q in G["rooms"].items() if n not in ("Balcony", "Dining, half outside")]
    gone = []
    for o in list(col.objects):
        if o.type != "MESH" or "built" in o or not len(o.data.vertices):
            continue
        q = np.array([(o.matrix_world @ Vector(v))[:] for v in o.bound_box])
        lo, hi = q.min(0), q.max(0)
        if any(lo[0] < x1 and hi[0] > x0 and lo[1] < y1 and hi[1] > y0 and lo[2] < z + 2.6 and hi[2] > z for x0, x1, y0, y1, z in rooms_) and in_a_room(o):
            gone.append(o.name)
            bpy.data.objects.remove(o)
    print(f"=> {len(gone)} plants taken away whose leaves reached into a room:", *sorted({n.split(".")[0] for n in gone}), flush=True)


def water_lily(x, y, z):
    """One plant: leaves that lie on the water around it, and a blue flower that stands over them"""
    pad = mesh(
        "pad",
        [(0, 0, 0)] + [(math.cos(a), math.sin(a), 0.03 * math.sin(a * 3)) for a in np.linspace(0.25, 6.03, 18)],
        [[0, i, i + 1] for i in range(1, 18)],
        [LIME],
    )
    for k in range(9):
        a, far = 2.4 * k + random.uniform(-0.3, 0.3), 0.16 + 0.05 * k + random.uniform(-0.03, 0.05)
        px, py = x + far * math.cos(a), y + far * math.sin(a)
        if under(px, py)[1] == "Water":
            put(pad, px, py, z + 0.006 + 0.001 * k, random.uniform(0.10, 0.19))
    if random.random() < 0.6:
        c = Clay()
        for j in range(14):
            a = j * 2.4
            c.blade((0, 0, 0.02), (math.cos(a), math.sin(a), 0.5 + 0.05 * j), 0.11, 0.04, 0.1, 0, 2, 0.2, 0.3)
        put(mesh("lily", c.v, c.f, [BLUE], c.w), x + 0.1, y, z + 0.06)


def planting():
    """What the plan of plants says, and nothing else: a picture that shows more green than the gardener gets is not true"""
    for kind, x, y, high, turn in G["plants"]:  # the plan of plants, as the gardener gets it
        z = under(x, y)[2]
        if z is None:
            continue
        if kind == "water lily":
            water_lily(x, y, z)
            continue
        if kind == "water chestnut":  # it stands on the shelf, and under() tells where the water ends above it
            z -= 0.12
        o = plants.stand(col, kind, x, y, z - 0.02, high, turn, int(1000 * x + 10 * y))
        for turn_ in range(12):  # no leaf grows through a wall into a room: the plant is turned, and after some tries cut back, as a gardener would
            if not in_a_room(o):
                break
            o.rotation_euler.z += 0.55
            if turn_ > 4:
                o.scale *= 0.88
        else:
            print(f"=> {kind} at {x:.2f}, {y:.2f} still reaches into a room. Give it another place in planting.py")
    for n, pieces in STONES.items():
        pts = np.vstack(pieces)
        lo, hi = pts.min(0), pts.max(0)
        far = np.hypot(*(pts[:, :2] - pts[:, :2].mean(0)).T)
        a = pts[far.argmax(), :2] - pts[:, :2].mean(0)  # the way in which it is longest
        long = 2.1 * far.max()
        stone(
            ("namaqualand_boulder_02", "namaqualand_boulder_05", "boulder_01")[n % 3],
            *(lo + hi)[:2] / 2,
            lo[2],
            long,
            math.atan2(a[1], a[0]),
            hi[2] - lo[2],
            long * 0.80,
        )
    for line, (y0, y1, level) in zip(G["outlines"], G["pools"]):
        for _ in range(26 if y1 < 40 else 110):  # stones on the bottom
            x, y = random.uniform(min(a for a, _ in line), max(a for a, _ in line)), random.uniform(y0 + 0.2, y1 - 0.1)
            if under(x, y)[1] == "Water":
                stone(
                    "namaqualand_boulder_05",
                    x,
                    y,
                    level - (0.55 if y1 < 40 else random.choice((0.34, 0.80, 1.28))) - 0.05,
                    random.uniform(0.10, 0.34),
                    random.uniform(0, 6.28),
                )


def fish(seed, back, side):
    """The body of a fish, 0.6 m long, dark above and light at the side"""
    v, f, w, n, k = [], [], [], 13, 8
    for i in range(n):
        s_ = i / (n - 1)
        deep = 0.085 * math.sin(math.pi * min(1, s_ * 0.92 + 0.06)) ** 0.75
        bend = 0.05 * math.sin(s_ * 3.2 + seed)
        v += [(bend + 0.55 * deep * math.cos(6.283 * q / k), 0.6 * s_, deep * 1.25 * math.sin(6.283 * q / k)) for q in range(k)]
    for i in range(n - 1):
        for q in range(k):
            f.append([i * k + q, i * k + (q + 1) % k, (i + 1) * k + (q + 1) % k, (i + 1) * k + q])
            w.append(0 if q in (1, 2) else 1)
    b, e = len(v), 0.05 * math.sin(3.2 + seed)
    v += [(e, 0.57, 0), (e + 0.02, 0.73, 0.09), (e, 0.68, 0), (e - 0.02, 0.73, -0.09)]
    f += [[b, b + 1, b + 2], [b, b + 2, b + 3]]
    w += [0, 0]
    return mesh("fish", v, f, [mat("back", back, rough=0.3), mat("side", side, rough=0.2)], w)


G_ = 1.618034
ICO = [
    (-1, G_, 0),
    (1, G_, 0),
    (-1, -G_, 0),
    (1, -G_, 0),
    (0, -1, G_),
    (0, 1, G_),
    (0, -1, -G_),
    (0, 1, -G_),
    (G_, 0, -1),
    (G_, 0, 1),
    (-G_, 0, -1),
    (-G_, 0, 1),
]
ICO_FACES = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8)]
ICO_FACES += [(3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]


def threads():
    """Falling water: two thin skins that leave the stone with a little speed and bend down as anything does that falls, drops that have left them,
    and the foam where they land"""
    ball = [(x * s, y * s, z * s) for s in (1 / math.sqrt(1 + 1.618**2),) for x, y, z in ICO]
    v, f, w = [], [], []

    def drop(x, y, z, r, flat=1.0):
        k = len(v)
        v.extend((x + r * a, y + r * b, z + r * c * flat) for a, b, c in ball)
        f.extend([k + q for q in face] for face in ICO_FACES)
        w.extend([1] * len(ICO_FACES))

    for a, b, y, foot, lip in FALLS:
        down, columns, rows = lip - foot, max(8, int((b - a) / 0.02)), 14
        lands = lambda speed, fall: y - 0.035 + speed * math.sqrt(2 * fall / 9.81)
        for speed in (0.26, 0.36):
            wave, k0 = [random.uniform(0, 6.28) for _ in range(3)], len(v)
            for c in range(columns + 1):
                x = a + (b - a) * c / columns
                own = speed + 0.030 * math.sin(7 * x + wave[0]) + 0.018 * math.sin(19 * x + wave[1]) + 0.010 * math.sin(47 * x + wave[2])
                v += [(x, lands(own, down * (r / rows) ** 1.6) + 0.045 * min(1, r / 2), lip + 0.004 - down * (r / rows) ** 1.6) for r in range(rows + 1)]
            f += [[k0 + c * (rows + 1) + r + q for q in (0, 1, rows + 2, rows + 1)] for c in range(columns) for r in range(rows)]
            w += [0] * (columns * rows)
        there = lands(0.31, down) + 0.045
        for _ in range(int((b - a) * 170)):
            fall = down * random.random() ** 0.6
            drop(random.uniform(a, b), lands(random.uniform(0.22, 0.44), fall) + 0.045, lip - fall, random.uniform(0.0012, 0.0032))
        for _ in range(int((b - a) * 150)):  # what splashes up
            drop(random.uniform(a, b), there + random.gauss(0, 0.05), foot + abs(random.gauss(0, 0.03)), random.uniform(0.0012, 0.0035))
        for _ in range(int((b - a) * 420)):  # foam, close together where the water lands and lost a hand's width further
            drop(random.uniform(a - 0.03, b + 0.03), there + random.gauss(0.03, 0.055), foot, random.uniform(0.002, 0.008), 0.45)
    me = mesh("threads", v, f, [veil(), DROP], w)
    col.objects.link(bpy.data.objects.new("threads", me))


def life():
    grunter = [fish(s_, (0.050, 0.043, 0.030), (0.17, 0.145, 0.095)) for s_ in range(3)]  # good to eat, brown as the bed, about 0.4 m
    tones = (((0.05, 0.20, 0.26), (0.32, 0.42, 0.40)), ((0.45, 0.07, 0.03), (0.36, 0.42, 0.36)), ((0.06, 0.15, 0.30), (0.40, 0.36, 0.20)))
    rainbow = [fish(s_, c, d) for s_, (c, d) in enumerate(tones)]  # about 0.1 m, against mosquitoes
    y0, y1, z = G["pools"][-1]
    pebbles = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in col.objects if o.name.startswith("bottom")])
    for k in range(40):
        x, y = random.uniform(14.9, 18.4), random.uniform(38.5, 45.2)
        long = random.uniform(0.6, 0.8)
        bed = pebbles[np.argmin(((pebbles[:, :2] - (x, y)) ** 2).sum(1)), 2]
        if under(x, y)[1] == "Water" and bed < z - 0.42:  # they keep to the deep part, with water over their backs
            put(grunter[k % 3], x, y, z - 0.26, long)
    for a, b, lv in G["pools"]:
        for school in range(3):
            cx, cy, way = 18.1 + random.uniform(-0.25, 0.25), random.uniform(a + 1, min(b, 45) - 1), random.uniform(0, 6.28)
            for k in range(9):
                x, y = cx + random.gauss(0, 0.16), cy + random.gauss(0, 0.25)
                if under(x, y)[1] == "Water":
                    put(rainbow[(k + school) % 3], x, y, lv - 0.07, random.uniform(0.15, 0.20), way + random.gauss(0, 0.3))
    # what people leave about, and the lamps
    A, M_, D = G["floors"]
    tx, ty = G["table"]
    if not PHOTO:
        cube("lamp over the table", tx - 0.04, tx + 0.04, ty - 1.2, ty + 1.2, D + 1.72, D + 1.76, LAMP)
        for y in (ty - 1.0, ty + 1.0):
            cube("cable of the lamp", tx - 0.004, tx + 0.004, y - 0.004, y + 0.004, D + 1.76, 2.92, M["Dark metal"])
    for x, y, zz, p in (
        (13.715, 33.9, D + 2.3, 24),
        (13.715, 36.2, D + 2.3, 24),
        (8.833, 36.6, D + 2.5, 34),
        (8.641, 32.0, D + 2.5, 28),
        (9.218, 12.8, A + 2.35, 34),
        (13.518, 12.0, A + 2.35, 20),
        (15.65, 21.0, M_ + 2.4, 14),
        (15.65, 16.4, A + 1.9, 10),
        (15.65, 26.5, D + 2.9, 12),
        (4.187, 37, D + 2.5, 20),
        (13.024, 26.4, M_ + 2.5, 18),
        (13.024, 16.5, M_ + 2.5, 16),
        (6.035, 23.5, M_ + 2.3, 10),
        (8.737, 33.6, 4.45, 34),
        (9.026, 36.2, 4.45, 30),
        (7.678, 30.5, 4.4, 12),
        (3.798, 17.0, M_ + 2.3, 14),
    ):
        if not PHOTO:  # in a photograph only the lamps of the model give light
            light(x, y, zz, p)
    for k in range(0 if PHOTO else 6):  # the table is laid for a few
        a, b = tx + (-1) ** k * 0.36, ty - 1.05 + 0.42 * k
        cube("plate", a - 0.11, a + 0.11, b - 0.11, b + 0.11, D + 0.751, D + 0.763, M["White"])
    for x, y, s in () if PHOTO else ((tx, ty - 0.4, 0.10), (tx, ty + 0.3, 0.13)):  # leaves of the garden in a bowl
        cube("bowl", x - s / 2, x + s / 2, y - s / 2, y + s / 2, D + 0.75, D + 0.75 + s, M["Stone"])
        put(BROAD["alocasia"][0], x, y, D + 0.72 + s, 0.22)


def study():
    """What lies where somebody works. It lies on the desk of the model, so that it goes where the desk goes"""
    with open(SRC, "rb") as file:
        solids = pickle.load(file)  # noqa: S301 - written by places.py a moment ago
    chairs = [v.mean(0) for name, _, _, v, _ in solids if re.match(r"Chair of (the upper room|suite)", name)]
    for name, _, _, v, _ in solids:
        if not re.match(r"(Long desk|Desk) of the upper room.*top", name):
            continue
        (x0, y0, _), (x1, y1, z) = v.min(0), v.max(0)
        side = 1 if np.mean([q[0] for q in chairs if q[2] > z - 1.2 and abs(q[1] - (y0 + y1) / 2) < 2]) > (x0 + x1) / 2 else -1  # where one sits
        at = lambda d: (x1 if side > 0 else x0) - side * d  # this far in from the edge at which one sits
        for y in np.linspace(y0, y1, 5)[1::2] if y1 - y0 > 2 else [(y0 + y1) / 2]:
            cube("laptop", *sorted((at(0.20), at(0.43))), y - 0.16, y + 0.16, z, z + 0.015, M["Dark metal"])
            cube("laptop, screen", *sorted((at(0.43), at(0.445))), y - 0.16, y + 0.16, z + 0.01, z + 0.23, M["Dark metal"])
        cube("cup", *sorted((at(0.22), at(0.29))), y + 0.24, y + 0.31, z, z + 0.09, M["White"])
        cube("paper", *sorted((at(0.12), at(0.33))), y - 0.52, y - 0.22, z, z + 0.005, M["White"])


def light(x, y, z, watts):
    watts *= 1.8 * ON
    if not watts:
        return
    a = bpy.data.lights.new("lamp", "AREA")
    a.energy, a.size, a.color = watts, 0.6, (1, 0.74, 0.47)
    o = bpy.data.objects.new("lamp", a)
    o.location = (x, y, z)
    col.objects.link(o)


around()
bottom()
planting()
outside_only()
threads()
before = {o.name for o in bpy.data.objects}  # what comes after this was brought by us: each thing is asked whether it is held and why it is there
life()
study()
eye, at, lens, expo, tall = SHOTS[SHOT]
if PHOTO:
    photo.dress(HERE, SHOT)
    GROWS = ("lawn", "mat rush", "beach cabbage", "hedge", "pandanus", "pad", "lily", "fish")  # they grow or swim
    BROUGHT = [
        o
        for o in bpy.data.objects
        if o.name not in before and o.type == "MESH" and o.name.split(".")[0] not in GROWS and "island_tree" not in o.name and o.users_collection
    ]

w = bpy.data.worlds.new("w")
sc.world, w.use_nodes = w, True
n, l = w.node_tree.nodes, w.node_tree.links
if PHOTO:
    photo.light(HERE, w, *HOURS[PHOTO[5]][:4])
else:
    sun = Vector(
        {
            "garden": (-0.45, 0.62, 0.62),
            "table": (-0.62, 0.42, 0.66),
            "study": (-0.62, 0.42, 0.66),
            "terraces": (0.55, 0.50, 0.58),
            "court": (0.30, -0.45, 0.80),
            "stream": (0.22, 0.30, 0.90),
            "pond": (-0.45, 0.35, 0.80),
            "balcony": (-0.45, 0.35, 0.80),
        }.get(SHOT, (-0.62, -0.42, 0.62))
    ).normalized()  # nobody has said yet where north is
    e = n.new("ShaderNodeTexSky")
    e.sky_type, e.sun_disc, e.sun_elevation, e.sun_rotation = "NISHITA", False, math.asin(sun.z), math.atan2(sun.x, sun.y)
    e.altitude, e.air_density, e.dust_density, e.ozone_density = 5, 1.0, 1.2, 1.6
    l.new(e.outputs[0], n["Background"].inputs[0])
    n["Background"].inputs[1].default_value = 0.28
    s = bpy.data.lights.new("sun", "SUN")
    s.energy, s.angle, s.color = 4.6, math.radians(0.8), (1, 0.84, 0.64)
    so = bpy.data.objects.new("sun", s)
    so.rotation_euler = sun.to_track_quat("Z", "Y").to_euler()
    col.objects.link(so)
c = bpy.data.cameras.new("eye")
c.lens, c.clip_start, c.clip_end, c.sensor_fit = lens, 0.05, 12000, "HORIZONTAL"
co = bpy.data.objects.new("eye", c)
co.location = eye
d = Vector(at) - Vector(eye)
if SHOT == "air":
    co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
else:
    co.rotation_euler = (math.radians(90), 0, math.atan2(-d.x, d.y))
    c.shift_y = (d.z / Vector((d.x, d.y, 0)).length) * lens / 36
col.objects.link(co)
sc.camera = co
if PHOTO:
    c.dof.use_dof, c.dof.aperture_fstop = True, PHOTO[6]
    c.dof.focus_distance = (Vector(PHOTO[7]) - Vector(eye)).dot(d.normalized())
sc.render.engine = "CYCLES"
sc.render.threads_mode, sc.render.threads = "FIXED", len(os.sched_getaffinity(0))  # as many as it may use, and not as many as there are
pr = bpy.context.preferences.addons["cycles"].preferences
pr.compute_device_type = "CUDA"
pr.get_devices()
for q in pr.devices:
    q.use = q.type == "CUDA"
cy = sc.cycles
cy.device, cy.samples, cy.use_adaptive_sampling, cy.adaptive_threshold = "GPU", SPP, True, 0.015
cy.use_denoising, cy.denoiser, cy.max_bounces, cy.diffuse_bounces, cy.transparent_max_bounces, cy.sample_clamp_indirect = True, "OPENIMAGEDENOISE", 10, 5, 32, 6
sc.render.resolution_x, sc.render.resolution_y = WID, int(WID * tall)
sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", "AgX - Punchy", 0.5 if PHOTO else expo
sc.render.filepath = os.path.abspath(OUT)
sc.render.image_settings.file_format = "PNG"
if PHOTO:
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces, cy.transmission_bounces, cy.adaptive_threshold = 14, 7, 6, 12, 0.008
    sc.view_settings.look = "AgX - Base Contrast"


FALLS_BY_ITSELF = ("food_", "bananas", "book", "wooden_bowl", "bread board", "loose cushion")  # what lies in a heap finds its place as it does at home


def in_a_wall(push=None):
    """Things that only the pictures bring and that reach into a wall, by how much: they come out on its other side, where somebody else lives"""
    deps, out = bpy.context.evaluated_depsgraph_get(), []
    for o in BROUGHT:
        me = o.evaluated_get(deps).data
        v = np.empty(3 * len(me.vertices), np.float32)
        me.vertices.foreach_get("co", v)
        m = np.array(o.matrix_world)
        v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        if push and o.name.startswith(push[0]):  # a planted fault
            v = v + np.array(push[1])
        for k, (x0, x1, y0, y1, z, way, openings) in enumerate(G["walls"], 1):
            deep = np.minimum(np.minimum(v[:, 0] - x0, x1 - v[:, 0]), np.minimum(v[:, 1] - y0, y1 - v[:, 1]))
            deep = np.where((v[:, 2] > z + 0.01) & (v[:, 2] < z + 2.4), deep, -1)
            along = v[:, 0] if way == "x" else v[:, 1]
            for a, b, sill, head in openings:
                deep = np.where((along > a) & (along < b) & (v[:, 2] > z + sill) & (v[:, 2] < z + head), -1, deep)
            if len(deep) and deep.max() > 0.008:  # a cushion gives way by less
                out.append(f"{o.name}: {deep.max() * 1000:.0f} mm in wall {k} at {np.round(v[deep.argmax()], 2).tolist()}")
    return out


def floating(lift=None, settle=False):
    """Is everything held that only the pictures bring along: chairs, books, towels, fruit? Each piece has to touch something that is held, within 5 mm.
    settle: what is only laid down, such as fruit in a bowl, sinks until it lies"""
    for o in BROUGHT:
        if lift and o.name.startswith(lift):  # a planted fault
            o.matrix_world = Matrix.Translation((0, 0, 0.05)) @ o.matrix_world
    bpy.context.view_layer.update()
    deps, near = bpy.context.evaluated_depsgraph_get(), 0.005
    trees, los, his, pts = [], [], [], []
    for o in BROUGHT:
        me = o.evaluated_get(deps).data
        v = np.empty(3 * len(me.vertices), np.float32)
        me.vertices.foreach_get("co", v)
        m = np.array(o.matrix_world)
        v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        trees.append(BVHTree.FromPolygons([Vector(q) for q in v.tolist()], [list(f.vertices) for f in me.polygons]))
        los.append(v.min(0))
        his.append(v.max(0))
        pts.append(v if len(v) < 400 else np.vstack([v[np.argsort(v[:, 2])[:150]], v[:: max(1, len(v) // 250)]]))
    lo, hi, n = np.array(los), np.array(his), len(BROUGHT)
    close = lambda t, p: any(t.find_nearest(Vector(q), near)[0] is not None for q in p.tolist())
    held = [close(tree, p) or bool(tree.overlap(t)) for p, t in zip(pts, trees)]
    new = [i for i in range(n) if held[i]]
    while new:  # from what is held to what lies on it
        i = new.pop()
        for j in np.flatnonzero((lo < hi[i] + near).all(1) & (hi > lo[i] - near).all(1)):
            if not held[j] and (trees[i].overlap(trees[j]) or close(trees[i], pts[j]) or close(trees[j], pts[i])):
                held[j] = True
                new.append(j)
        if settle and not new:  # the lowest of what is still loose falls onto what is held
            loose = [k for k in range(n) if not held[k] and BROUGHT[k].name.startswith(FALLS_BY_ITSELF)]
            if loose:
                k = min(loose, key=lambda q: lo[q][2])
                below = [tree] + [trees[q] for q in np.flatnonzero((lo[:, :2] < hi[k][:2]).all(1) & (hi[:, :2] > lo[k][:2]).all(1)) if held[q]]
                drop = min((h[3] for p in pts[k].tolist() for t in below if (h := t.ray_cast(Vector(p), Vector((0, 0, -1)), 0.5))[0] is not None), default=None)
                held[k] = True  # if it finds nothing to lie on, the check after this one says so
                if drop is not None:
                    BROUGHT[k].location.z -= drop - 0.0004
                    move = Vector((0, 0, 0.0004 - drop))
                    me = BROUGHT[k].evaluated_get(deps).data
                    m = Matrix.Translation(move) @ BROUGHT[k].matrix_world
                    trees[k] = BVHTree.FromPolygons([m @ q.co for q in me.vertices], [list(f.vertices) for f in me.polygons])
                    lo[k], hi[k] = lo[k] + np.array(move), hi[k] + np.array(move)
                    pts[k] = pts[k] + np.array(move, np.float32)
                new.append(k)
    return [(BROUGHT[i].name, *(round(float(q), 2) for q in (lo[i] + hi[i]) / 2)) for i in range(n) if not held[i]]


OUTSIDE = (  # where somebody stops who walks around the home, and what they look at
    ("street", (17.5, -6.5, 1.6), (11, 2, 1.2)),
    ("car gate from the street", (6.5, -6.0, 1.6), (4.3, 3, 1.0)),
    ("from the gate to the door", (13.6, 1.2, 1.7), (13.5, 9.9, 1.2)),
    ("spring", (13.9, 4.7, 1.7), (18.2, 5.8, 0.0)),
    ("porch and cars", (11.5, 7.2, 1.8), (4.0, 4.5, 0.8)),
    ("yard with the washing", (7.3, 7.9, 1.8), (4.4, 7.3, 1.1)),
    ("side way from the street", (1.0, 6.2, 1.7), (1.0, 16, 0.4)),
    ("side way middle", (1.0, 17.5, 1.1), (1.0, 30, -0.6)),
    ("side way lower end", (1.0, 30.5, 0.35), (1.0, 41, -1.4)),
    ("court from its steps", (8.8, 15.5, 1.5), (8.8, 27, -0.2)),
    ("court from the stair", (8.9, 28.3, 1.1), (8.6, 16, -0.2)),
    ("way across the court", (7.0, 20.85, 1.1), (15, 20.85, 0.4)),
    ("way along the stream upper end", (15.6, 10.2, 1.8), (15.7, 22, 0.3)),
    ("way along the stream lower end", (15.6, 29.5, 0.4), (15.6, 18, 0.6)),
    ("seat over the stream", (15.4, 20.85, 1.1), (18.6, 20.85, 0.0)),
    ("stream upwards", (18.0, 25.0, 0.4), (18.1, 14, -0.3)),
    ("dining place from the kitchen side", (11.4, 31.2, 0.35), (15.6, 38.5, -0.5)),
    ("dining place from the sea side", (15.9, 38.9, 0.35), (11.2, 30.8, -0.4)),
    ("cooking place", (13.6, 32.2, 0.35), (11.4, 30.3, -0.5)),
    ("terrace of the parents", (6.9, 40.0, 0.3), (2.3, 40.0, -0.5)),
    ("terrace to the pond", (8.8, 40.0, 0.3), (15.5, 40.6, -0.6)),
    ("steps beds and seat", (8.9, 42.6, -0.6), (4.0, 40.8, -1.4)),
    ("steps from the terrace", (8.8, 39.7, 0.3), (8.8, 45, -2.0)),
    ("pool from the gate", (8.8, 43.3, -0.6), (4.5, 46.5, -2.2)),
    ("pool towards the pond", (1.5, 47.9, -0.6), (12.5, 44.0, -1.6)),
    ("sign at the pool gate", (9.35, 44.1, -0.75), (9.60, 42.9, -1.25)),
    ("pond", (14.0, 47.9, -0.6), (17.2, 41.5, -2.2)),
    ("pond from the edge of the terrace", (16.25, 36.9, -0.52), (18.3, 41.0, -2.3)),
    ("socket of the cooking place", (12.80, 31.98, -0.52), (12.70, 31.66, -0.60)),
    ("gate to the pond", (12.2, 42.35, -0.6), (15.5, 42.4, -1.6)),
    ("garden from its end", (9.0, 48.9, -0.6), (9.0, 39, -0.2)),
    ("stair to the upper room", (7.6, 23.6, 1.0), (7.6, 28.0, 0.9)),
    # from above: nobody who walks through the home sees a wall that ends higher than its roof
    ("roof of the front", (9.0, 1.0, 9.5), (9.5, 11.5, 3.0)),
    ("roofs on the left", (-3.5, 17.0, 7.5), (4.5, 27.0, 2.0)),
    ("roofs over the court", (8.7, 11.0, 8.5), (8.7, 24.0, 1.0)),
    ("roofs on the stream side", (21.5, 19.0, 7.0), (13.5, 30.0, 1.5)),
    ("roofs to the sea", (9.0, 52.0, 9.0), (9.0, 38.0, 2.0)),
)


def bare():
    """Which objects show a surface that nobody gave a material? They would stand there white, as boots once did"""
    out = set()
    for o in sc.objects:
        if o.type == "MESH" and not o.hide_render and o.data.polygons:
            slots = [k.material for k in o.material_slots]
            index = np.zeros(len(o.data.polygons), np.int32)
            o.data.polygons.foreach_get("material_index", index)
            if any(k >= len(slots) or slots[k] is None for k in np.unique(index)):
                out.add(o.name)
    return sorted(out)


def clear_of_things(e, q, near=1.1):
    """Nobody looks at a terrace with a shutter before the nose: the nearest place from where one sees something"""
    way = math.atan2(q.y - e.y, q.x - e.x)
    fan = [Vector((math.cos(way + a), math.sin(way + a), h)) for a in np.linspace(-0.45, 0.45, 5) for h in (-0.25, 0.0, 0.1)]
    for r in np.arange(0.0, 1.3, 0.2):
        for a in np.linspace(0, 2 * math.pi, 9)[:-1]:
            p = e + Vector((r * math.cos(a), r * math.sin(a), 0))
            if min(((tree.ray_cast(p, d, near)[3]) or near) for d in fan) >= near:
                return p
    return e


def stand_level(name, e, q):
    """What is upright stays upright in the picture: the camera is held level and only its lens is shifted, as for any photograph of a house"""
    way = q - e
    up = math.atan2(way.z, way.xy.length)
    if name.startswith("room"):  # also where one stands close to the wall: a door that leans tells nothing about the room
        up = max(-0.42, min(0.42, up))
    level = not name.startswith("outside roof") and abs(up) < 0.55
    c.lens = 24 if name.startswith("seen") else 17  # what an eye takes in without turning, or a whole room
    c.shift_y = c.lens * math.tan(up) / c.sensor_width if level else 0
    co.location, co.rotation_euler = e, (Vector((way.x, way.y, 0)) if level else way).to_track_quat("-Z", "Y").to_euler()


BODY = (  # who is there: the name of the thing, what somebody does, the eye above the floor, how far in from its front, looks along or against
    (r"Sofa of|Sofa beside|Armchair|Sofa bed", "sits", 1.10, 0.45, -1),
    (r"Dining chair|Chair |Seat on the balcony|Seat for shoes|Bench|Seat of the trail|Seat over", "sits", 1.18, 0.22, -1),
    (r"Stool at", "sits", 1.42, 0.17, -1),
    (r"Bed of", "lies", 0.95, None, -1),
    (r"Kitchen row|Second kitchen row|Laundry row|Cooking place", "works", 1.58, -0.40, 1),
    (r"Kitchen island", "works", 1.58, -0.40, 1),
    (r"Basin", "stands", 1.58, -0.40, 1),
    (r"Toilet", "sits", 1.18, 0.30, -1),
)


def seen():
    """What somebody sees who is there: sits on the seat, lies in the bed, works at the desk, walks the way. [(name, eye, what they look at)]"""
    model, out, done = json.load(open(G["model"])), [], set()
    comps = {q["name"]: q for q in model["components"]}
    for i in model["instances"]:
        kind = next((b for b in BODY if re.match(b[0], i["name"])), None)
        if not kind or (i["name"].startswith("Dining chair ") and i["name"] not in ("Dining chair 5", "Dining chair 10")):
            continue  # of twelve chairs at one table three tell it
        _, does, high, deep, way = kind
        pts = np.array([np.add(p, v) for b in comps[i["comp"]]["body"] for p in b["outline"] for v in ((0, 0, 0), b["vec"])], float)
        lo, hi = pts.min(0), pts.max(0)
        at = Matrix(i["M"])
        y = hi[1] - 0.30 if deep is None else lo[1] + deep  # the head of a bed lies at its far end
        eye = at @ Vector(((lo[0] + hi[0]) / 2, y, 0))
        ahead = (at.to_3x3() @ Vector((0, way, 0))).normalized()
        eye.z = at.translation.z + high
        drop = {"works": -0.45, "stands": -0.10, "lies": 0.0}.get(does, -0.10)
        if (does, i["name"]) not in done:
            done.add((does, i["name"]))
            out.append((f"seen {does} {i['name']}", eye, eye + ahead + Vector((0, 0, drop))))
    walk = G.get("trail", [])
    for k, (a, b) in enumerate(zip(walk, walk[1:]), 1):  # the trail, from bend to bend
        e = Vector((*a, (under(*a)[2] or 0) + 1.58))
        out.append((f"seen walks trail {k:02d}", e, Vector((*b, (under(*b)[2] or 0) + 1.10))))
    return out


WARM = 1.20  # red against blue on pale walls: so much of the light of the lamps one still sees


def rooms(folder):
    """Every room from two corners, and the places outside, as somebody sees them who walks through with a list"""
    os.makedirs(folder, exist_ok=True)
    c.lens, c.shift_y, c.dof.use_dof, views = 17, 0, False, []

    def free(p, q):
        hit = tree.ray_cast(Vector(p), (Vector(q) - Vector(p)).normalized(), 9.0)[0]
        return (hit - Vector(p)).length if hit else 9.0

    around_ = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, -1), (0, 0, 1))]
    for name, (x0, x1, y0, y1, z) in G["rooms"].items():
        mid, got = Vector(((x0 + x1) / 2, (y0 + y1) / 2, z + 0.9)), []
        for x in np.linspace(x0 + 0.30, x1 - 0.30, 6):
            for y in np.linspace(y0 + 0.30, y1 - 0.30, 6):
                e = Vector((x, y, z + 1.60))
                if min(free(e, e + d) for d in around_) < 0.20 or (mid - e).xy.length < 0.35:
                    continue
                way = math.atan2(mid.y - e.y, mid.x - e.x)
                fan = [free(e, e + Vector((math.cos(way + a), math.sin(way + a), -0.25))) for a in np.linspace(-0.7, 0.7, 9)]
                got.append((np.mean([min(f, (mid - e).xy.length * 2.2) for f in fan]), way, e))
        if not got:
            print("no place to stand in", name)
            continue
        first = max(got, key=lambda g: g[0])
        other = max(got, key=lambda g: g[0] * (0.3 + abs(math.sin((g[1] - first[1]) / 2))))
        views += [(f"room {name} {k}", e, Vector((mid.x, mid.y, z + 0.95))) for k, (_, _, e) in enumerate((first, other), 1)]
    views += [(f"outside {n}", Vector(p), Vector(q)) for n, p, q in OUTSIDE]
    views += seen()
    views = [v for v in views if re.search(os.environ.get("ONLY", "^(room|outside)"), v[0])]  # a few of them, to judge a change
    views = [(n, clear_of_things(e, q), q) if n.startswith("outside") else (n, e, q) for n, e, q in views]
    part, parts = map(int, os.environ.get("PART", "0/1").split("/"))  # one process keeps more in memory with every picture: 3/8 is the fourth of 8 runs
    views = views[part::parts]
    if not views:
        return print("no view in this part")
    cy.adaptive_threshold = 0.03
    sc.render.use_persistent_data = True  # the scene stays in memory from one picture to the next
    for k, (name, e, q) in enumerate(views):
        stand_level(name, e, q)
        sc.view_settings.exposure, cy.samples, sc.render.resolution_x, sc.render.resolution_y = 1.2, 8, 100, 75
        meter = sc.render.filepath = os.path.join(folder, "meter.png")
        # the eye gets used to the light of lamps and still sees a white wall as white. A camera has to be told: half of the warmth stays
        sc.view_settings.use_white_balance, sc.view_settings.white_balance_temperature = name.startswith(("room", "seen")), 6500
        for _ in range(4):
            bpy.ops.render.render(write_still=True)
            i = bpy.data.images.load(meter, check_existing=False)
            rgb = np.array(i.pixels[:]).reshape(-1, 4)[:, :3]
            lum = rgb @ (0.2126, 0.7152, 0.0722)
            pale = rgb[(np.ptp(rgb, axis=1) < 0.40) & (rgb.min(1) > 0.38)]  # light walls and floors, and neither wood nor a red cushion
            warm = float(pale[:, 0].mean() / max(pale[:, 2].mean(), 1e-3)) if len(pale) > 500 else 1.0
            if warm > WARM and sc.view_settings.use_white_balance:
                sc.view_settings.white_balance_temperature = max(3300, sc.view_settings.white_balance_temperature * (WARM / warm) ** 0.7)
            aim = 0.58 if name.startswith("room") else 0.50 if name.startswith("outside") else 0.54  # light walls have to look light
            more = 3.2 * (aim - 0.5 * lum.mean() - 0.5 * np.median(lum)) / aim
            if (lum > 0.95).mean() > 0.16 and not name.startswith("room"):  # dark leaves before a bright pond: the light parts lead, or they burn out
                more = min(more, -0.2)
            sc.view_settings.exposure += float(np.clip(more, -2.2, 2.2))
        cy.samples, sc.render.resolution_x, sc.render.resolution_y = SPP, WID, WID * 3 // 4
        plain = os.path.join(folder, name.replace(",", "").replace("'", "").replace(" ", "-").lower())
        for tone in os.environ.get("TONES", "").split(";"):  # the same view with the lining in several colours, for somebody to choose
            if tone:
                word, _, rgb = tone.partition("=")
                paint = next(n for n in M["Lining boards"].node_tree.nodes if n.type == "MIX" and n.data_type == "RGBA")
                paint.inputs[7].default_value = (*(float(v) for v in rgb.split(",")), 1)
            sc.render.filepath = plain + (f"-{word}" if tone else "") + ".png"
            bpy.ops.render.render(write_still=True)
        print(f"view {k + 1} of {len(views)}: {name}", flush=True)
    os.remove(meter)


def book(folder):
    """The pictures of this hour in render/book.json, as a photographer takes them: level, measured, sharp where it matters"""
    os.makedirs(folder, exist_ok=True)
    with open(os.environ.get("PAGES", os.path.join(os.path.dirname(os.path.abspath(__file__)), "book.json")), encoding="utf-8") as file:
        asked = json.load(file)
    pages = [q for q in (asked["pictures"] if isinstance(asked, dict) else asked) if q["hour"] == SHOT[5:] and re.search(os.environ.get("ONLY", ""), q["name"])]
    meter = os.path.join(folder, f"meter-{SHOT}.png")
    sc.render.use_persistent_data = True
    for q in pages:
        e, to, high = Vector(q["eye"]), Vector(q["at"]), q.get("tall", 0.707)
        stand_level("book", e, to)
        c.lens = q["lens"]
        c.shift_y = c.lens * math.tan(math.atan2((to - e).z, (to - e).xy.length)) / c.sensor_width
        c.dof.use_dof, c.dof.aperture_fstop = "sharp" in q, q.get("stop", 5.6)
        if "sharp" in q:
            c.dof.focus_distance = (Vector(q["sharp"]) - e).dot((to - e).normalized())
        sc.view_settings.exposure, cy.samples, sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = 0.5, 24, 200, int(200 * high), meter
        for _ in range(4):
            bpy.ops.render.render(write_still=True)
            i = bpy.data.images.load(meter, check_existing=False)
            lum = np.array(i.pixels[:]).reshape(-1, 4)[:, :3] @ (0.2126, 0.7152, 0.0722)
            aim = q.get("light", 0.42)
            sc.view_settings.exposure += float(np.clip(3.2 * (aim - 0.5 * float(np.mean(lum)) - 0.5 * float(np.median(lum))) / aim, -2.0, 2.0))
        sc.view_settings.look = q.get("look", "AgX - Medium High Contrast")
        wide = int(WID * q.get("share", 1))  # of the page
        cy.samples, sc.render.resolution_x, sc.render.resolution_y = min(SPP, 96), wide, int(wide * high)
        sc.render.filepath = os.path.join(folder, q["name"] + ".png")
        bpy.ops.render.render(write_still=True)
        print(f"book: {q['name']}, exposure {sc.view_settings.exposure:.2f}", flush=True)
    os.remove(meter)


if BOOK:
    floating(settle=True)
    book(OUT)
    sys.exit()
if SHOT == "photo-rooms":
    floating(settle=True)
    left = floating()
    print(f"=> {len(BROUGHT)} things that only the pictures bring; {len(left)} not held", *left[:80], sep="\n", flush=True)
    inside = in_a_wall()
    print(f"=> {len(inside)} of them reach into a wall", *inside[:40], sep="\n", flush=True)
    things = []  # for why.py --things: what is it called, and where does it stand
    for o in BROUGHT:
        q = np.array([(o.matrix_world @ Vector(v))[:] for v in o.bound_box])
        things.append([o.name, q.min(0).round(3).tolist(), q.max(0).round(3).tolist()])
    with open(os.path.join(os.path.dirname(os.path.abspath(OUT)), "things.json"), "w") as file:
        json.dump(things, file)
    white = bare()
    print(f"=> {len(sc.objects)} objects; {len(white)} show a surface without a material", *white[:40], sep="\n", flush=True)
    if WID:
        rooms(OUT)
    else:
        BROUGHT[0].material_slots[0].material = None
        print("noticed" if len(bare()) > len(white) else "MISSED ", " a thing without a material", flush=True)
        books = in_a_wall(("book", (0.0, -0.12, 0.0)))
        print("noticed" if len(books) > len(inside) else "MISSED ", " books pushed 120 mm into the wall behind their shelf", flush=True)
        planted = floating("cup")
        print("noticed" if len(planted) > len(left) else "MISSED ", " cups 50 mm above the table", flush=True)
    sys.exit()
if PHOTO:  # a photographer measures the light first
    floating(settle=True)
    small = os.path.abspath(OUT).replace(".png", "-meter.png")
    for _ in range(4):
        sc.render.resolution_x, sc.render.resolution_y, cy.samples, sc.render.filepath = 200, int(200 * tall), 24, small
        bpy.ops.render.render(write_still=True)
        i = bpy.data.images.load(small, check_existing=False)
        lum = np.array(i.pixels[:]).reshape(-1, 4)[:, :3] @ (0.2126, 0.7152, 0.0722)
        mid = 0.5 * float(np.mean(lum)) + 0.5 * float(np.median(lum))
        sc.view_settings.exposure += float(np.clip(3.2 * (0.42 - mid) / 0.42, -2.0, 2.0)) + (expo if _ == 3 else 0)
        print(f"light: {mid:.3f}, exposure {sc.view_settings.exposure:.2f}")
    os.remove(small)
    sc.render.resolution_x, sc.render.resolution_y, cy.samples, sc.render.filepath = WID, int(WID * tall), SPP, os.path.abspath(OUT)
bpy.ops.render.render(write_still=True)
