"""What turns the measured model into a photograph: materials with their true size, scanned things in the measured places, a lawn of blades,
evening light, and what people leave about. scene.py calls it. Nothing here moves a wall or changes a size.

`s` is the picture program itself, whose helpers are used from here.
"""

import json
import math
import os
import random
import re

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector


def nodes(m):
    return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def picture(s, m, tex, kind, scale, uv=False, turn=0.0):
    """One map of a scanned material. uv: laid along the grain of each part, else from all sides"""
    import os

    n, l, _ = nodes(m)
    f = next(f for f in os.listdir(f"{s.AS}/tex") if f.startswith(f"{tex}_{kind}"))
    co, mp, i = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping"), n.new("ShaderNodeTexImage")
    mp.inputs["Scale"].default_value, mp.inputs["Rotation"].default_value = (1 / scale,) * 3, (0, 0, turn)
    i.image = bpy.data.images.load(f"{s.AS}/tex/{f}", check_existing=True)
    if not uv:
        i.projection, i.projection_blend = "BOX", 0.1
    if kind != "diff":
        i.image.colorspace_settings.name = "Non-Color"
    l.new(co.outputs["UV" if uv else "Object"], mp.inputs[0])
    l.new(mp.outputs[0], i.inputs[0])
    return i


def scanned(s, name, tex, scale, tone=None, mix=0.0, bump=0.6, uv=False, turn=0.0, rough=(0.0, 1.0), part_tone=0.0):
    """A scanned surface. tone, mix: drawn towards this colour; rough: from, to; part_tone: how much one part differs from the next"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l, b = nodes(m)
    c = picture(s, m, tex, "diff", scale, uv, turn).outputs[0]
    if tone:
        x = n.new("ShaderNodeMix")
        x.data_type, x.blend_type, x.inputs["Factor"].default_value, x.inputs[7].default_value = "RGBA", "MIX", mix, (*tone, 1)
        l.new(c, x.inputs[6])
        c = x.outputs[2]
    if part_tone:
        inf, mr, hs = n.new("ShaderNodeObjectInfo"), n.new("ShaderNodeMapRange"), n.new("ShaderNodeHueSaturation")
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1 - part_tone, 1 + part_tone
        l.new(inf.outputs["Random"], mr.inputs[0])
        l.new(mr.outputs[0], hs.inputs["Value"])
        l.new(c, hs.inputs["Color"])
        c = hs.outputs[0]
    l.new(c, b.inputs["Base Color"])
    r, mr = picture(s, m, tex, "rough", scale, uv, turn), n.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rough
    l.new(r.outputs[0], mr.inputs[0])
    l.new(mr.outputs[0], b.inputs["Roughness"])
    k = n.new("ShaderNodeNormalMap")
    k.inputs["Strength"].default_value = bump
    l.new(picture(s, m, tex, "nor", scale, uv, turn).outputs[0], k.inputs["Color"])
    l.new(k.outputs[0], b.inputs["Normal"])
    return m


def slabs(s, name, wide, long, tone, vary=0.07, joint=0.004, rough=(0.35, 0.75), offset=0.0, stain="white_plaster_02"):
    """Stone in slabs of a size that is sold, each a little different, with a fine joint between them"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l, b = nodes(m)
    co, br = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexBrick")
    br.offset, br.squash = offset, 1.0
    for k, v in (("Scale", 1.0), ("Mortar Size", joint / 2), ("Mortar Smooth", 0.2), ("Brick Width", long), ("Row Height", wide)):
        br.inputs[k].default_value = v
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (*[t * (1 - vary) for t in tone], 1), (*[min(1, t * (1 + vary)) for t in tone], 1)
    br.inputs["Mortar"].default_value = (*[t * 0.42 for t in tone], 1)
    l.new(co.outputs["Object"], br.inputs["Vector"])
    i = picture(s, m, stain, "diff", 1.9)
    x, g = n.new("ShaderNodeMix"), n.new("ShaderNodeRGBToBW")
    x.data_type, x.blend_type, x.inputs["Factor"].default_value = "RGBA", "SOFT_LIGHT", 0.75
    l.new(i.outputs[0], g.inputs[0])
    l.new(br.outputs["Color"], x.inputs[6])
    l.new(g.outputs[0], x.inputs[7])
    l.new(x.outputs[2], b.inputs["Base Color"])
    mr = n.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.25, 0.6
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rough
    l.new(g.outputs[0], mr.inputs[0])
    l.new(mr.outputs[0], b.inputs["Roughness"])
    bp = n.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value, bp.invert = 0.5, 0.003, True
    l.new(br.outputs["Fac"], bp.inputs["Height"])
    k = n.new("ShaderNodeNormalMap")
    k.inputs["Strength"].default_value = 0.25
    l.new(picture(s, m, stain, "nor", 1.9).outputs[0], k.inputs["Color"])
    l.new(k.outputs[0], bp.inputs["Normal"])
    l.new(bp.outputs[0], b.inputs["Normal"])
    return m


def bagged(s, name="block, bagged with lime", tone=(0.66, 0.615, 0.53), inside=False):
    """Block of 390 x 190, rubbed with a thin lime slurry: one feels the joints more than one sees them, the grey comes through in places, and rain has run down it"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l, b = nodes(m)
    co, sp, add, cb, br = (n.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeCombineXYZ", "ShaderNodeTexBrick"))
    l.new(co.outputs["Object"], sp.inputs[0])
    l.new(sp.outputs[0], add.inputs[0])
    l.new(sp.outputs[1], add.inputs[1])
    l.new(add.outputs[0], cb.inputs[0])
    l.new(sp.outputs[2], cb.inputs[1])
    br.offset = 0.5
    for k, v in (("Scale", 1.0), ("Mortar Size", 0.009), ("Mortar Smooth", 1.0), ("Brick Width", 0.4), ("Row Height", 0.2)):
        br.inputs[k].default_value = v
    shade = lambda q: (*[t * q for t in tone], 1)
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value, br.inputs["Mortar"].default_value = shade(0.975), shade(1.02), shade(0.955)
    l.new(cb.outputs[0], br.inputs["Vector"])

    def patches(scale, stretch, lo, hi, colour, under, much):
        mp, ns, rm, x = (n.new(k) for k in ("ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeMapRange", "ShaderNodeMix"))
        mp.inputs["Scale"].default_value, ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value = (1, 1, stretch), scale, 8
        rm.inputs["From Min"].default_value, rm.inputs["From Max"].default_value, rm.inputs["To Max"].default_value = lo, hi, much
        x.data_type = "RGBA"
        x.inputs[7].default_value = (*colour, 1)
        for a, c in (
            (co.outputs["Object"], mp.inputs[0]),
            (mp.outputs[0], ns.inputs["Vector"]),
            (ns.outputs["Fac"], rm.inputs[0]),
            (rm.outputs[0], x.inputs[0]),
            (under, x.inputs[6]),
        ):
            l.new(a, c)
        return x.outputs[2]

    if inside:  # limewash in several thin coats: no rain, no grey, and still never quite one tone
        c = patches(1.1, 1.0, 0.45, 0.75, shade(0.93)[:3], br.outputs["Color"], 0.6)
    else:
        c = patches(5.0, 1.0, 0.56, 0.74, (0.47, 0.45, 0.41), br.outputs["Color"], 0.55)  # the block shows through
        c = patches(1.1, 1.0, 0.45, 0.75, (0.60, 0.545, 0.44), c, 0.45)  # the lime is never one tone
        c = patches(7.0, 0.07, 0.58, 0.80, (0.38, 0.35, 0.29), c, 0.35)  # rain
    l.new(c, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.92
    joints, k = n.new("ShaderNodeBump"), n.new("ShaderNodeNormalMap")
    joints.inputs["Strength"].default_value, joints.inputs["Distance"].default_value, joints.invert = 0.40, 0.004, True
    k.inputs["Strength"].default_value = 0.9
    l.new(picture(s, m, "white_plaster_02", "nor", 0.9).outputs[0], k.inputs["Color"])
    l.new(k.outputs[0], joints.inputs["Normal"])
    l.new(br.outputs["Fac"], joints.inputs["Height"])
    l.new(joints.outputs[0], b.inputs["Normal"])
    return m


def glazed(s, name, tone, wide=0.20, high=0.065):
    """Tiles glazed by hand, laid in bond on a wall: no two of one tone, and none quite flat"""
    m = bagged(s, name, tone)
    n, l, b = nodes(m)
    br = next(q for q in n if q.type == "TEX_BRICK")
    for k, v in (("Mortar Size", 0.0022), ("Mortar Smooth", 0.1), ("Brick Width", wide), ("Row Height", high)):
        br.inputs[k].default_value = v
    br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (*[t * 0.80 for t in tone], 1), (*[t * 1.18 for t in tone], 1)
    br.inputs["Mortar"].default_value = (0.50, 0.48, 0.43, 1)
    l.new(br.outputs["Color"], b.inputs["Base Color"])
    ns, bp = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    ns.inputs["Scale"].default_value, bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = 14, 0.25, 0.004
    l.new(ns.outputs[0], bp.inputs["Height"])
    l.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.16
    return m


def printed(s):
    """A print of quiet colours: a line where water meets sky, each time another weather"""
    m = bpy.data.materials.new("print")
    m.use_nodes = True
    n, l, b = nodes(m)
    co, ob, sp, ns, ad, rm = (
        n.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeObjectInfo", "ShaderNodeSeparateXYZ", "ShaderNodeTexNoise", "ShaderNodeMath", "ShaderNodeValToRGB")
    )
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value, ns.inputs["Scale"].default_value, ns.inputs["Detail"].default_value = (0.7, 0.7, 5.0), 2.2, 7
    l.new(co.outputs["Object"], mp.inputs[0])
    l.new(ob.outputs["Random"], mp.inputs["Location"])
    l.new(mp.outputs[0], ns.inputs["Vector"])
    l.new(co.outputs["Generated"], sp.inputs[0])
    ad.operation, ad.inputs[2].default_value = "MULTIPLY_ADD", 0.0
    ad.inputs[1].default_value = 0.30
    l.new(ns.outputs[0], ad.inputs[0])
    l.new(sp.outputs[2], ad.inputs[2])
    e = rm.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0.10, (0.36, 0.30, 0.215, 1), 1.0, (0.72, 0.70, 0.64, 1)
    for p, c in ((0.38, (0.17, 0.23, 0.215)), (0.56, (0.25, 0.32, 0.315)), (0.60, (0.60, 0.545, 0.44)), (0.78, (0.56, 0.575, 0.55))):
        e.new(p).color = (*c, 1)
    l.new(ad.outputs[0], rm.inputs[0])
    l.new(rm.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.8
    return m


def mosaic(s):
    """The pool: matte ceramic mosaic of 48 mm in the green and grey of a rock pool, and the net of light that water throws on it"""
    m = slabs(s, "mosaic", 0.050, 0.050, (0.33, 0.385, 0.335), 0.22, 0.003, (0.35, 0.6))
    n, l, b = nodes(m)
    old = b.inputs["Base Color"].links[0].from_socket
    co, mp, v1, v2, a, r, x = (
        n.new(k)
        for k in (
            "ShaderNodeTexCoord",
            "ShaderNodeMapping",
            "ShaderNodeTexVoronoi",
            "ShaderNodeTexNoise",
            "ShaderNodeVectorMath",
            "ShaderNodeValToRGB",
            "ShaderNodeMix",
        )
    )
    v1.feature, v1.inputs["Scale"].default_value, v2.inputs["Scale"].default_value = "DISTANCE_TO_EDGE", 3.4, 2.1
    a.operation, a.inputs[1].default_value = "MULTIPLY_ADD", (0.5, 0.5, 0.5)
    l.new(co.outputs["Object"], v2.inputs["Vector"])
    l.new(v2.outputs["Color"], a.inputs[0])
    l.new(co.outputs["Object"], a.inputs[2])
    l.new(a.outputs[0], v1.inputs["Vector"])
    r.color_ramp.interpolation = "EASE"
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = 0.0, 0.16
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (1.5, 1.5, 1.42, 1), (0.92, 0.92, 0.92, 1)
    l.new(v1.outputs["Distance"], r.inputs[0])
    x.data_type, x.blend_type, x.inputs["Factor"].default_value = "RGBA", "MULTIPLY", 1.0
    l.new(old, x.inputs[6])
    l.new(r.outputs[0], x.inputs[7])
    l.new(x.outputs[2], b.inputs["Base Color"])
    return m


def materials(s):
    """Named as in the model, so that every part keeps what the drawings say it is made of"""
    M = s.M
    M["Stone"] = bagged(s)
    M["Wall"] = scanned(s, "lime plaster", "white_plaster_02", 1.6, (0.80, 0.76, 0.69), 0.80, 0.35, rough=(0.55, 0.95))
    M["Wall outside"] = scanned(s, "lime plaster, weathered", "white_plaster_02", 1.6, (0.62, 0.565, 0.475), 0.80, 0.35, rough=(0.55, 0.95))
    M["Paving"] = slabs(s, "limestone 600 x 600", 0.6, 0.6, (0.60, 0.545, 0.455), rough=(0.5, 0.9))
    M["Floor"] = slabs(s, "limestone 1200 x 600", 0.6, 1.2, (0.60, 0.555, 0.475), 0.05, 0.002, (0.34, 0.66), 0.5)
    M["Timber"] = scanned(s, "spotted gum, oiled", "teak_veneer", 1.5, (0.215, 0.105, 0.052), 0.62, 0.35, True, rough=(0.28, 0.62), part_tone=0.20)
    M["Timber outside"] = scanned(
        s, "spotted gum, greying in the weather", "teak_veneer", 1.5, (0.235, 0.170, 0.120), 0.74, 0.45, True, rough=(0.45, 0.85), part_tone=0.16
    )
    M["Timber light"] = scanned(s, "hoop pine and oak", "oak_veneer_01", 1.6, (0.47, 0.315, 0.19), 0.30, 0.3, True, math.pi / 2, (0.35, 0.7), 0.10)
    M["Ceiling"] = scanned(s, "cedar boards", "japanese_cedar_planks", 1.35, (0.50, 0.405, 0.285), 0.78, 0.4, rough=(0.45, 0.8))
    M["Rafter"] = scanned(s, "rafters of hoop pine", "oak_veneer_01", 1.6, (0.47, 0.365, 0.245), 0.62, 0.3, True, math.pi / 2, (0.45, 0.8), 0.08)
    M["Stone light"] = slabs(s, "honed worktop", 9.0, 9.0, (0.70, 0.66, 0.59), 0.0, 0.0, (0.16, 0.32))
    M["Pool tile"] = mosaic(s)
    M["Floor boards"] = scanned(s, "floor of spotted gum, oiled", "wood_floor_deck", 1.55, (0.285, 0.205, 0.14), 0.74, 0.25, rough=(0.30, 0.6))
    M["Granite"] = slabs(s, "granite, honed", 0.4, 1.2, (0.30, 0.295, 0.28), 0.06, 0.002, (0.30, 0.55))
    M["Concrete"] = scanned(s, "off-form concrete", "concrete_floor_02", 2.4, (0.43, 0.42, 0.40), 0.55, 0.4, rough=(0.6, 0.95))
    M["Grass"] = scanned(s, "earth under the lawn", "grass_ground", 1.3, (0.085, 0.115, 0.030), 0.55, 0.8)
    M["Soil"] = scanned(s, "leaf litter", "leaves_forest_ground", 1.5, (0.060, 0.042, 0.022), 0.62, 1.0)
    M["Linen"] = cloth(s, "linen, washed", (0.76, 0.71, 0.62))
    M["Cushion"] = cloth(s, "linen, clay", (0.46, 0.25, 0.15))
    M["Tile hand"] = glazed(s, "tiles glazed by hand, saltbush", (0.33, 0.37, 0.31))
    M["Rug"], M["Rug dark"] = cloth(s, "rug of wool and jute", (0.52, 0.45, 0.345)), cloth(s, "rug, dark", (0.26, 0.275, 0.235))
    M["Mirror"] = s.mat("mirror", (0.88, 0.89, 0.88), rough=0.015, metal=1.0)
    M["Paper"], M["Print"] = s.mat("paper", (0.80, 0.78, 0.72), rough=0.9), printed(s)
    M["Dark glass"] = s.mat("black glass", (0.012, 0.012, 0.013), rough=0.08)
    M["Mesh"] = bpy.data.materials.new("mesh against flies")
    M["Mesh"].use_nodes = True
    mn, ml, mb = nodes(M["Mesh"])
    clear, mixed = mn.new("ShaderNodeBsdfTransparent"), mn.new("ShaderNodeMixShader")
    mb.inputs["Base Color"].default_value, mixed.inputs[0].default_value = (0.03, 0.03, 0.03, 1), 0.24
    ml.new(clear.outputs[0], mixed.inputs[1])
    ml.new(mb.outputs[0], mixed.inputs[2])
    ml.new(mixed.outputs[0], mn["Material Output"].inputs[0])
    s.CORD, s.SAGE, s.PALE = (
        cloth(s, "paper cord", (0.62, 0.50, 0.33)),
        cloth(s, "linen, saltbush", (0.33, 0.37, 0.31)),
        cloth(s, "linen, bleached", (0.82, 0.80, 0.75)),
    )
    tone = tuple(float(q) for q in os.environ.get("LINING", "0.74,0.79,0.71").split(","))  # pale eucalypt
    M["Wall inside"] = bagged(s, "block, limewashed inside", (0.80, 0.775, 0.715), inside=True)
    M["Lining boards"] = scanned(s, "lining boards, painted", "wood_planks", 1.35, tone, 0.95, 0.35, turn=math.pi / 2, rough=(0.45, 0.65))
    M["Boards"] = scanned(s, "boards of spotted gum, greying", "wood_planks", 1.35, (0.33, 0.265, 0.205), 0.55, 0.7, rough=(0.6, 0.95))
    for k, tone in (("Roof", (0.23, 0.235, 0.235)), ("Roof seam", (0.23, 0.235, 0.235))):
        n, l, b = nodes(M[k])
        b.inputs["Base Color"].default_value, b.inputs["Metallic"].default_value = (*tone, 1), 0.55
        ns, mr = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMapRange")
        ns.inputs["Scale"].default_value, mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.3, 0.30, 0.52
        l.new(ns.outputs[0], mr.inputs[0])
        l.new(mr.outputs[0], b.inputs["Roughness"])


def cloth(s, name, tone, thin=0.0):
    m = scanned(s, name, "rough_linen", 0.45, tone, 0.90, 0.9, rough=(0.8, 1.0), part_tone=0.05)
    n, l, b = nodes(m)
    b.inputs["Sheen Weight"].default_value = 0.35
    if thin:  # light comes through a curtain
        o, t, x = n["Material Output"], n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
        t.inputs[0].default_value, x.inputs[0].default_value = (*tone, 1), thin
        l.new(b.outputs[0], x.inputs[1])
        l.new(t.outputs[0], x.inputs[2])
        l.new(x.outputs[0], o.inputs[0])
    return m


def grain(me):
    """The grain of wood runs along the length of each part, as it is sawn"""
    v = np.array([q.co for q in me.vertices])
    if not len(v):
        return
    order = np.argsort(np.ptp(v, axis=0))
    long, off = int(order[2]), random.random() * 7
    uv = me.uv_layers.new(name="grain").data
    for f in me.polygons:
        across = int(np.argmax(np.abs(np.array(f.normal))))
        rest = [k for k in range(3) if k != across]
        u = long if long in rest else rest[0]
        w = next(k for k in rest if k != u)
        for i in f.loop_indices:
            p = v[me.loops[i].vertex_index]
            uv[i].uv = (p[u] + off, p[w] + off * 0.37)


# ---- furniture made for this house: plain, of spotted gum, cord and linen
def soft(s, name, w, d, h, m, at, seed=0, wrinkle=0.006, n=34):
    """A cushion as it lies after somebody has got up: full in the middle, pulled in at the corners, a little creased"""
    r = random.Random(seed)
    a = [r.uniform(0, 6.28) for _ in range(8)]
    v, f = [], []
    for side in (1, -1):
        k0 = len(v)
        for j in range(n + 1):
            for i in range(n + 1):
                p, q = 2 * i / n - 1, 2 * j / n - 1
                full = max(0.0, (1 - abs(p) ** 5) * (1 - abs(q) ** 5)) ** 0.42
                x = w / 2 * p * (1 - 0.035 * (1 - q * q))
                y = d / 2 * q * (1 - 0.035 * (1 - p * p))
                fold = (
                    math.sin(7 * p + 3 * q + a[0]) * math.sin(5 * q - 2 * p + a[1]) + 0.6 * math.sin(13 * p * q + a[2]) + 0.4 * math.sin(17 * q + 9 * p + a[3])
                )
                dent = -0.10 * h * math.exp(-((p - 0.15 * math.cos(a[4])) ** 2 + (q - 0.1) ** 2) * 3) if side > 0 else 0
                v.append((x, y, side * h / 2 * full + wrinkle * fold * full + dent))
        for j in range(n):
            for i in range(n):
                c = [k0 + j * (n + 1) + i, k0 + j * (n + 1) + i + 1, k0 + (j + 1) * (n + 1) + i + 1, k0 + (j + 1) * (n + 1) + i]
                f.append(c if side > 0 else c[::-1])
    o = bpy.data.objects.new(name, s.mesh(name, v, f, [m]))
    o.matrix_world = at
    s.col.objects.link(o)


def spun(s, name, p, q, r0, r1, m, belly=0.0, n=12, at=None):
    """A round piece of timber from p to q, a little fuller in its middle"""
    c = s.Clay()
    p, q = Vector(p), Vector(q)
    pts = [tuple(p + (q - p) * t) for t in (0, 0.02, 0.25, 0.5, 0.75, 0.98, 1)]
    rad = [r0 * 0.86, r0, r0 + (r1 - r0) * 0.25 + belly * 0.7, (r0 + r1) / 2 + belly, r0 + (r1 - r0) * 0.75 + belly * 0.7, r1, r1 * 0.86]
    c.tube(pts, rad, 0, n)
    k = len(c.v)
    c.f += [list(range(n))[::-1], list(range(k - n, k))]
    c.w += [0, 0]
    o = bpy.data.objects.new(name, s.mesh(name, c.v, c.f, [m], c.w))
    if at is not None:
        o.matrix_world = at
    s.col.objects.link(o)


def plank(s, name, size, at, m, soft_edge=0.006):
    w, d, h = size
    v = [(x, y, z) for z in (-h / 2, h / 2) for x, y in ((-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2))]
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    me.materials.append(m)
    grain(me)
    o = bpy.data.objects.new(name, me)
    b = o.modifiers.new("edge", "BEVEL")
    b.width, b.segments = soft_edge, 3
    o.matrix_world = at
    s.col.objects.link(o)


T = Matrix.Translation


def chair_of_cord(s, at, seed):
    """Four turned legs, a bent rail for the back, a seat woven of cord. Its front is the side of its negative y axis"""
    wood, cord = s.M["Timber"], s.CORD
    for x in (-0.205, 0.205):
        spun(s, "chair leg", (x, -0.205, 0), (x * 0.97, -0.195, 0.445), 0.0125, 0.0165, wood, 0.003, at=at)
        spun(s, "chair back post", (x * 0.92, 0.215, 0), (x * 0.90, 0.200, 0.45), 0.0125, 0.0165, wood, 0.002, at=at)
        spun(s, "chair back post, upper", (x * 0.90, 0.200, 0.45), (x * 1.02, 0.262, 0.775), 0.0165, 0.0120, wood, 0.001, at=at)
        for z in (0.17, 0.29):
            spun(s, "chair stretcher", (x * 0.98, -0.20, z), (x * 0.92, 0.208, z), 0.007, 0.007, wood, 0.003, 8, at)
    for y, z in ((-0.20, 0.23), (0.208, 0.20)):
        spun(s, "chair stretcher", (-0.19, y, z), (0.19, y, z), 0.007, 0.007, wood, 0.003, 8, at)
    c = s.Clay()  # the rail that one leans on
    pts = [
        (0.232 * math.sin(t), 0.215 + 0.062 * math.cos(t) ** 0.7 if math.cos(t) > 0 else 0.215, 0.765 + 0.012 * math.cos(t))
        for t in np.linspace(-1.45, 1.45, 15)
    ]
    c.tube(pts, [0.013 + 0.007 * math.cos(t) for t in np.linspace(-1.45, 1.45, 15)], 0, 12)
    o = bpy.data.objects.new("chair rail", s.mesh("chair rail", c.v, c.f, [wood], c.w))
    o.matrix_world = at
    s.col.objects.link(o)
    n = 28
    v = [
        ((i / n - 0.5) * 0.43, (j / n - 0.5) * 0.41, 0.452 - 0.020 * (1 - (2 * i / n - 1) ** 2) * (1 - (2 * j / n - 1) ** 2) + 0.0022 * ((i + j) % 2))
        for j in range(n + 1)
        for i in range(n + 1)
    ]
    v += [(x, y, z - 0.030) for x, y, z in v]
    k = (n + 1) ** 2
    f = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(n) for i in range(n)]
    f += [[k + q for q in c_[::-1]] for c_ in f]
    ring = (
        [i for i in range(n + 1)]
        + [(j + 1) * (n + 1) + n for j in range(n)]
        + [n * (n + 1) + n - 1 - i for i in range(n)]
        + [(n - 1 - j) * (n + 1) for j in range(n - 1)]
    )
    f += [[ring[i], ring[i - 1], k + ring[i - 1], k + ring[i]] for i in range(len(ring))]
    o = bpy.data.objects.new("chair seat of cord", s.mesh("chair seat of cord", v, f, [cord]))
    o.matrix_world = at
    s.col.objects.link(o)


def daybed(s, at, w, d, seats, seed, arms=True):
    """A low frame of timber with loose cushions of linen"""
    wood, linen = s.M["Timber"], s.M["Linen"]
    r = random.Random(seed)
    plank(s, "sofa frame", (w, d - 0.10, 0.055), at @ T((w / 2, d / 2 - 0.02, 0.215)), wood)
    for x in (0.07, w - 0.07):
        for y in (0.08, d - 0.14):
            spun(s, "sofa leg", (x, y, 0), (x, y, 0.19), 0.017, 0.024, wood, at=at)
    lean = Matrix.Rotation(-0.20, 4, "X")
    plank(s, "sofa back rail", (w, 0.030, 0.085), at @ T((w / 2, d - 0.045, 0.600)) @ lean, wood)
    for k in range(int(w / 0.42) + 1):
        x = 0.05 + (w - 0.10) * k / int(w / 0.42)
        plank(s, "sofa back slat", (0.036, 0.020, 0.40), at @ T((x, d - 0.085, 0.415)) @ lean, wood, 0.003)
    if arms:
        for x in (0.035, w - 0.035):
            plank(s, "sofa arm", (0.070, d - 0.16, 0.026), at @ T((x, d / 2 - 0.02, 0.555)), wood)
            spun(s, "sofa arm post", (x, 0.10, 0.24), (x, 0.10, 0.545), 0.013, 0.013, wood, at=at)
            spun(s, "sofa arm post", (x, d - 0.20, 0.24), (x, d - 0.20, 0.545), 0.013, 0.013, wood, at=at)
    room = w - (0.15 if arms else 0.02)
    each = room / seats
    for k in range(seats):
        x = (w - room) / 2 + each * (k + 0.5)
        soft(
            s,
            "seat cushion",
            each - 0.008,
            d - 0.17,
            0.165,
            linen,
            at @ T((x, d / 2 - 0.035, 0.325)) @ Matrix.Rotation(r.uniform(-0.012, 0.012), 4, "Z"),
            seed + k,
            0.004,
        )
        soft(
            s,
            "back cushion",
            each - 0.03,
            0.46,
            0.175,
            linen,
            at
            @ T((x + r.uniform(-0.01, 0.01), d - 0.215, 0.610))
            @ Matrix.Rotation(math.radians(74 + r.uniform(-3, 3)), 4, "X")
            @ Matrix.Rotation(r.uniform(-0.04, 0.04), 4, "Z"),
            seed + 10 + k,
            0.007,
        )
    for k, (m, size) in enumerate(((s.M["Cushion"], 0.46), (s.SAGE, 0.40))):
        x = 0.33 + 0.10 * k if k == 0 else w - 0.36
        soft(
            s,
            "loose cushion",
            size,
            size,
            0.14,
            m,
            at @ T((x, d - 0.36 - 0.02 * k, 0.560)) @ Matrix.Rotation(math.radians(66), 4, "X") @ Matrix.Rotation(r.uniform(-0.35, 0.35), 4, "Z"),
            seed + 20 + k,
            0.008,
        )


def slab_table(s, at, w, d, h):
    """A thick board that has been somebody's bench before"""
    wood = s.M["Timber"]
    plank(s, "low table", (w, d, 0.045), at @ T((0, 0, h - 0.0225)), wood, 0.009)
    for x in (-w / 2 + 0.16, w / 2 - 0.16):
        plank(s, "low table leg", (0.040, d - 0.14, h - 0.045), at @ T((x, 0, (h - 0.045) / 2)), wood, 0.005)
    plank(s, "low table tie", (w - 0.32, 0.030, 0.055), at @ T((0, 0, 0.16)), wood, 0.004)


def bedding(s, at, w, long, seed, lived=True):
    """A bed of washed linen, made by somebody who had other things to do"""
    r = random.Random(seed)
    p = [r.uniform(0, 6.28) for _ in range(10)]
    n, k = 110, 120
    W, L, drop = w + 0.10, long + 0.03, 0.34
    v = []
    for j in range(k + 1):
        q = -0.02 + (L - 0.46) * j / k  # it is turned back below the pillows
        for i in range(n + 1):
            u = (i / n - 0.5) * (W + 2 * drop)
            over = max(0.0, abs(u) - W / 2)
            wave = 0.018 * math.sin(9 * q + p[0]) + 0.010 * math.sin(21 * q + p[1])
            crease = (
                0.010 * math.sin(6 * u + 4 * q + p[2]) * math.sin(5 * q - 3 * u + p[3])
                + 0.006 * math.sin(17 * u - 6 * q + p[4])
                + 0.004 * math.sin(31 * q + 12 * u + p[5])
            )
            x = max(-W / 2 - 0.020 - abs(wave) * 1.5, min(W / 2 + 0.020 + abs(wave) * 1.5, u)) if over > 0 else u
            foot = max(0.0, 0.10 - q) * 2.4
            z = 0.553 + crease * (1 if over == 0 else 0.4) - over - foot * foot * 1.6 + 0.02 * math.exp(-((j / k - 1) ** 2) * 200)
            v.append((x + W / 2, q, z))
    f = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(k) for i in range(n)]
    plank(s, "mattress", (w, long, 0.24), at @ T((w / 2 + 0.05, long / 2, 0.42)), s.M["Linen"], 0.03)
    o = bpy.data.objects.new("cover of linen", s.mesh("cover of linen", v, f, [s.M["Linen"]]))
    o.matrix_world = at
    s.col.objects.link(o)
    many = 1 if w < 1.3 else 2
    for i in range(many):
        x = 0.05 + w * (i + 0.5) / many
        soft(
            s,
            "pillow",
            0.70,
            0.46,
            0.17,
            s.PALE,
            at @ T((x + r.uniform(-0.02, 0.02), long - 0.20, 0.615)) @ Matrix.Rotation(r.uniform(-0.05, 0.05), 4, "Z"),
            seed + i,
            0.010,
        )
        soft(
            s,
            "pillow",
            0.66,
            0.44,
            0.15,
            s.M["Linen"],
            at @ T((x + r.uniform(-0.03, 0.03), long - 0.10, 0.725)) @ Matrix.Rotation(0.55, 4, "X") @ Matrix.Rotation(r.uniform(-0.08, 0.08), 4, "Z"),
            seed + 5 + i,
            0.010,
        )


OWN = ("Dining chair", "Chair of", "Chair for talks", "Seat on the balcony", "Sofa", "Armchair", "Low table", "Bed of")
KEEP = ("frame", "head")  # of a bed, the timber stays the model's own


PENDANT = re.compile(r"^Light \d+ \[L2[23]\] (Kitchen|Dining)")


def pendants(s):
    """The lamps over island and table: thrown stoneware, and a dome of woven cord. The model has them as rings"""
    clay = s.mat("stoneware shade", (0.50, 0.46, 0.39), rough=0.55)
    cord = cloth(s, "shade of woven cord", (0.60, 0.50, 0.36))
    for name, comp, at in places_of(s, "Light PD"):
        if not PENDANT.match(name):
            continue
        x, y, z = at.translation
        if comp.startswith("Light PDT"):
            curve = [(0.0, 0.004), (0.030, 0.0), (0.10, -0.012), (0.17, -0.055), (0.22, -0.13), (0.245, -0.22), (0.25, -0.30)]
            turned(s, "shade over the table", curve + [(r - 0.008, h) for r, h in reversed(curve[1:])], cord, x, y, z)
        else:
            curve = [(0.0, 0.004), (0.025, 0.0), (0.055, -0.015), (0.095, -0.07), (0.125, -0.14), (0.135, -0.19)]
            turned(s, "shade over the island", curve + [(r - 0.006, h) for r, h in reversed(curve[1:])], clay, x, y, z)


def replaced(name):
    if name == "Car" or name.startswith(("Car ", "Car 2")):
        return True  # one stands under a cover against the salt, the other one is out
    if name.startswith("Bed of"):
        return not name.split(" ")[-1] in KEEP and not any(q in name for q in KEEP)
    return name.startswith(OWN)


def furnish(s):
    """Each piece takes the place, the direction and the size of the thing in the model"""
    model = json.load(open(s.G["model"]))
    comps = {c["name"]: c for c in model["components"]}
    for k, i in enumerate(model["instances"]):
        if not i["name"].startswith(OWN):
            continue
        pts = np.array([np.add(p, v) for b in comps[i["comp"]]["body"] for p in b["outline"] for v in ((0, 0, 0), b["vec"])], float)
        lo, hi = pts.min(0), pts.max(0)
        w, d, h = hi - lo
        at = Matrix(i["M"]) @ T(tuple(lo))
        r = random.Random(k)
        if i["name"].startswith(("Dining chair", "Chair")):  # pushed back a little, as people leave them
            chair_of_cord(
                s,
                Matrix(i["M"])
                @ T((r.uniform(-0.015, 0.015), 0.03 + (0.16 if k % 5 == 0 else r.uniform(0, 0.05)), 0))
                @ Matrix.Rotation(r.gauss(0, 0.05) + (0.22 if k % 5 == 0 else 0), 4, "Z"),
                k,
            )
        elif i["name"].startswith(("Seat on the balcony", "Armchair")):
            daybed(s, at @ T(((w - 0.74) / 2, 0, 0)), 0.74, max(0.78, min(d, 0.86)), 1, k)
        elif i["name"].startswith("Sofa"):
            daybed(s, at, w, d, max(2, round(w / 0.78)), k)
        elif i["name"].startswith("Low table"):
            slab_table(s, at @ T((w / 2, d / 2, 0)), w, d, h)
        else:
            bedding(s, at, w - 0.10, d - 0.11, k)


# ---- a lawn, blade by blade, where the lens can tell
def lawn(s, eye, reach=16.0, many=260000):
    rng = np.random.default_rng(3)
    n = many
    ang, far = rng.uniform(0, 2 * np.pi, n), 0.6 + (reach - 0.6) * np.sqrt(rng.random(n)) * rng.random(n) ** 0.25
    x, y = eye[0] + far * np.cos(ang), eye[1] + far * np.sin(ang)
    keep, z = np.zeros(n, bool), np.zeros(n)
    grid = {}
    ways = s.G["gate"], s.G["car_gate"]

    def ground(a, b):  # the strip before the wall is grass too, as in every street there
        got = s.under(a, b)
        strip = got[1] is None and (-2.58 < b < -0.02 or b < -8.75) and not any(p - 0.05 < a < q + 0.05 and b > -3 for p, q in ways)
        return ("strip", "Grass", -0.03) if strip else got

    for i in range(n):  # the ground is asked once for each 10 cm, and exactly near an edge
        c = (int(x[i] * 10), int(y[i] * 10))
        if c not in grid:
            got = [ground(c[0] / 10 + a, c[1] / 10 + b) for a, b in ((0.0, 0.0), (0.1, 0.0), (0.0, 0.1), (0.1, 0.1))]
            grid[c] = got[0][2] if all(g[1] == "Grass" for g in got) else None
        if grid[c] is not None:
            keep[i], z[i] = True, grid[c]
    x, y, z, far = x[keep], y[keep], z[keep], far[keep]
    n = len(x)
    if not n:
        return
    high = rng.uniform(0.022, 0.050, n) * (1 + 0.35 * np.sin(x * 1.7 + 2 * np.sin(y * 1.1)))
    wide = 0.0016 + 0.0006 * far
    way, lean = rng.uniform(0, 2 * np.pi, n), rng.uniform(0.2, 1.0, n) * high
    dx, dy, sx, sy = np.cos(way) * lean, np.sin(way) * lean, -np.sin(way) * wide, np.cos(way) * wide
    v = np.stack(
        [
            np.stack([x - sx, y - sy, z], 1),
            np.stack([x + sx, y + sy, z], 1),
            np.stack([x + dx * 0.45 - sx * 0.8, y + dy * 0.45 - sy * 0.8, z + high * 0.62], 1),
            np.stack([x + dx * 0.45 + sx * 0.8, y + dy * 0.45 + sy * 0.8, z + high * 0.62], 1),
            np.stack([x + dx, y + dy, z + high], 1),
        ],
        1,
    ).reshape(-1, 3)
    k = np.arange(n) * 5
    loops = np.stack([k, k + 1, k + 3, k, k + 3, k + 2, k + 2, k + 3, k + 4], 1).reshape(-1)
    me = bpy.data.meshes.new("lawn")
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(loops))
    me.loops.foreach_set("vertex_index", loops)
    me.polygons.add(3 * n)
    me.polygons.foreach_set("loop_start", np.arange(3 * n) * 3)
    tone = me.attributes.new("tone", "FLOAT", "POINT")
    patch = 0.5 + 0.28 * np.sin(x * 0.9 + 1.3 * np.sin(y * 0.7)) * np.cos(y * 0.8)
    tone.data.foreach_set("value", np.repeat(np.clip(patch + rng.normal(0, 0.18, n), 0, 1), 5).astype(np.float32))
    me.update(calc_edges=True)
    m = bpy.data.materials.new("grass blades")
    m.use_nodes = True
    nn, l, b = nodes(m)
    at, r, t, x_, o = (
        nn.new("ShaderNodeAttribute"),
        nn.new("ShaderNodeValToRGB"),
        nn.new("ShaderNodeBsdfTranslucent"),
        nn.new("ShaderNodeMixShader"),
        nn["Material Output"],
    )
    at.attribute_name = "tone"
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (0.050, 0.095, 0.016, 1), (0.215, 0.235, 0.060, 1)
    l.new(at.outputs["Fac"], r.inputs[0])
    l.new(r.outputs[0], b.inputs["Base Color"])
    l.new(r.outputs[0], t.inputs[0])
    b.inputs["Roughness"].default_value, x_.inputs[0].default_value = 0.45, 0.35
    l.new(b.outputs[0], x_.inputs[1])
    l.new(t.outputs[0], x_.inputs[2])
    l.new(x_.outputs[0], o.inputs[0])
    me.materials.append(m)
    s.col.objects.link(bpy.data.objects.new("lawn", me))


# ---- small things that somebody made or left
def turned(s, name, outline, m, x, y, z, n=40):
    """A thing from the lathe or the wheel: outline of (radius, height)"""
    v = [(r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), h) for r, h in outline for j in range(n)]
    f = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(len(outline) - 1) for j in range(n)]
    me = s.mesh(name, v, f, [m])
    b = bmesh.new()
    b.from_mesh(me)
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(me)
    b.free()
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z)
    s.col.objects.link(o)
    return o


def hanging(s, name, x0, y0, x1, y1, z0, z1, m, folds=9, deep=0.05):
    """A curtain, or a towel over a rail"""
    n, k = 120, 26
    L = math.dist((x0, y0), (x1, y1))
    nx, ny = -(y1 - y0) / L, (x1 - x0) / L
    v = []
    for j in range(k + 1):
        t = j / k
        for i in range(n + 1):
            u = i / n
            d = deep * (0.55 + 0.45 * t) * math.sin(2 * math.pi * folds * (u + 0.012 * math.sin(5 * t + 9 * u))) + 0.012 * math.sin(23 * u + 4 * t)
            v.append((x0 + (x1 - x0) * u + nx * d, y0 + (y1 - y0) * u + ny * d, z1 + (z0 - z1) * t))
    f = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(k) for i in range(n)]
    s.col.objects.link(bpy.data.objects.new(name, s.mesh(name, v, f, [m])))


def lamp(s, x, y, z, watts, size=0.05, warm=(1, 0.60, 0.30)):
    a = bpy.data.lights.new("lamp", "POINT")
    a.energy, a.shadow_soft_size, a.color = watts, size, warm
    o = bpy.data.objects.new("lamp", a)
    o.location = (x, y, z)
    s.col.objects.link(o)


def glowing(name, colour, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    _, _, b = nodes(m)
    b.inputs["Base Color"].default_value = b.inputs["Emission Color"].default_value = (*colour, 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


def glass_ware():
    m = bpy.data.materials.new("drinking glass")
    m.use_nodes = True
    _, _, b = nodes(m)
    b.inputs["Transmission Weight"].default_value, b.inputs["Roughness"].default_value, b.inputs["IOR"].default_value = 1.0, 0.0, 1.45
    return m


def candle(s, x, y, z, light=1.6):
    """In a small glass, so that the wind from the sea leaves it alight"""
    wax, flame = s.M["White"], glowing("flame", (1.0, 0.55, 0.18), 60)
    turned(s, "candle glass", [(0.0, 0), (0.036, 0), (0.040, 0.004), (0.043, 0.10), (0.0415, 0.10), (0.0385, 0.006), (0, 0.006)], s.GLASSWARE, x, y, z)
    turned(s, "wax", [(0.0, 0.007), (0.036, 0.007), (0.037, 0.05), (0, 0.048)], wax, x, y, z)
    turned(s, "flame", [(0.0, 0.052), (0.004, 0.060), (0.0025, 0.074), (0, 0.082)], flame, x, y, z, 12)
    lamp(s, x, y, z + 0.075, light, 0.012, (1, 0.50, 0.20))


def table_for_dinner(s):
    """Laid for the family, a moment before they sit down"""
    x, y = s.G["table"]
    z = s.G["floors"][2] + 0.75
    clay, dark = (
        s.mat("stoneware", (0.62, 0.57, 0.49), rough=0.38),
        s.mat("dark stoneware", (0.10, 0.105, 0.10), rough=0.30),
    )
    steel, napkin = s.mat("cutlery", (0.55, 0.54, 0.52), rough=0.22, metal=1.0), cloth(s, "napkin", (0.42, 0.45, 0.40))
    runner = cloth(s, "runner", (0.66, 0.60, 0.50))
    v = [
        (x + (i / 6 - 0.5) * 0.36, y - 1.5 + 3.0 * j / 60, z + 0.0025 + 0.0014 * math.sin(j * 1.9 + i) + 0.001 * math.sin(i * 2.2 + j * 0.7))
        for j in range(61)
        for i in range(7)
    ]
    f = [[j * 7 + i, j * 7 + i + 1, (j + 1) * 7 + i + 1, (j + 1) * 7 + i] for j in range(60) for i in range(6)]
    s.col.objects.link(bpy.data.objects.new("runner", s.mesh("runner", v, f, [runner])))
    for side in (-1, 1):
        for k in range(5):
            a, b = x + side * (0.36 + random.uniform(-0.01, 0.01)), y + (k - 2) * 0.57 + random.uniform(-0.012, 0.012)
            turned(s, "plate", [(0, 0.004), (0.088, 0.004), (0.130, 0.018), (0.134, 0.021), (0.131, 0.0235), (0.090, 0.0095), (0, 0.0095)], clay, a, b, z)
            if (k + side) % 3:
                turned(
                    s,
                    "bowl",
                    [(0, 0.013), (0.040, 0.013), (0.072, 0.040), (0.079, 0.062), (0.076, 0.063), (0.066, 0.041), (0.036, 0.019), (0, 0.018)],
                    dark,
                    a,
                    b,
                    z,
                )
            else:
                s.cube("napkin", a - 0.045, a + 0.045, b - 0.08, b + 0.08, z + 0.0105, z + 0.020, napkin)
            for d, w, long in ((0.165, 0.010, 0.19), (0.187, 0.012, 0.20), (-0.165, 0.011, 0.19)):
                s.cube("cutlery", a - long / 2, a + long / 2, b + d - w / 2, b + d + w / 2, z + 0.001, z + 0.0035, steel)
            gx = a - side * 0.185
            turned(
                s,
                "cup",
                [(0, 0), (0.030, 0), (0.037, 0.030), (0.038, 0.082), (0.0355, 0.082), (0.034, 0.032), (0.027, 0.006), (0, 0.006)],
                clay if (k + side) % 2 else dark,
                gx,
                b + 0.12 * side,
                z,
            )
    for b in (-1.02, -0.02, 1.12):
        candle(s, x + random.uniform(-0.10, 0.10), y + b, z + 0.004)
    s.whole("wooden_bowl_01", x + 0.02, y - 0.33, z + 0.004, 0.105, 0.5, "LOD0")
    for n, k in (("food_lime_01", 5), ("food_lychee_01", 5), ("food_pomegranate_01", 2)):
        for _ in range(k):
            a, r = random.uniform(0, 6.28), random.uniform(0.0, 0.10)
            s.whole(
                n,
                x + 0.02 + r * math.cos(a),
                y - 0.33 + r * math.sin(a),
                z + 0.035 + random.uniform(0.0, 0.035),
                {"food_lime_01": 0.055, "food_lychee_01": 0.04, "food_pomegranate_01": 0.095}[n],
                detail="LOD0",
            )
    turned(
        s,
        "water jug",
        [
            (0, 0),
            (0.052, 0),
            (0.066, 0.05),
            (0.062, 0.12),
            (0.044, 0.19),
            (0.047, 0.235),
            (0.043, 0.235),
            (0.040, 0.19),
            (0.057, 0.12),
            (0.060, 0.05),
            (0.046, 0.008),
            (0, 0.008),
        ],
        clay,
        x - 0.06,
        y + 0.84,
        z + 0.004,
    )
    s.whole("ceramic_vase_02", x + 0.03, y + 0.27, z + 0.004, 0.20, 0.2, "LOD0")
    for k in range(5):  # a few leaves from the garden, cut an hour ago
        a = 1.25 * k
        s.one("calathea_orbifolia_01", x + 0.03 + 0.05 * math.cos(a), y + 0.27 + 0.05 * math.sin(a), z + 0.16, 0.30 + 0.05 * (k % 2), a)


def towel(s, at, wide, lies, hangs, m, seed=0):
    """A towel thrown over an edge: it lies for a while, then hangs"""
    r = random.Random(seed)
    a, n, k = [r.uniform(0, 6.28) for _ in range(5)], 26, 44
    v = []
    for j in range(k + 1):
        t = (lies + hangs) * j / k
        y, z = (t, 0.006) if t < lies else (lies + 0.012, 0.006 - (t - lies))
        for i in range(n + 1):
            x = (i / n - 0.5) * wide * (1 - 0.05 * j / k)
            f = 0.007 * math.sin(9 * x / wide + a[0]) * math.sin(5 * t + a[1]) + 0.004 * math.sin(23 * x / wide + 7 * t + a[2])
            fold = 0.014 * math.sin(11 * x / wide + a[3]) * max(0, t - lies) / max(hangs, 0.01)
            v.append((x + 0.04 * t * math.sin(a[4]), y + (fold if t >= lies else 0), z + (max(0, f) if t < lies else 0)))
    q = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(k) for i in range(n)]
    o = bpy.data.objects.new("towel", s.mesh("towel", v, q, [m]))
    thick = o.modifiers.new("thick", "SOLIDIFY")
    thick.thickness = 0.006
    o.matrix_world = at
    s.col.objects.link(o)


def left_behind(s):
    """What somebody put down a moment ago. Nothing is there to be admired"""
    P_ = s.G
    top, (a, _b), y = P_["garden"] + 0.45, P_["seats"][1], P_["seat_y"]
    blue = cloth(s, "towel, faded blue", (0.30, 0.37, 0.42))
    sand = cloth(s, "towel, sand", (0.66, 0.59, 0.47))
    towel(s, T((a + 0.75, y[0] + 0.02, top)), 0.62, 0.27, 0.30, blue, 3)
    towel(s, T((P_["seats"][0][1] - 1.0, y[0] + 0.03, top)) @ Matrix.Rotation(0.06, 4, "Z"), 0.60, 0.26, 0.24, sand, 8)
    s.whole("fishermans_hat", a + 1.45, y[0] + 0.15, top, 0.12, 0.7, "LOD0")


def places_of(s, start):
    """Where the things stand whose component or name begins like this: name, component, frame"""
    model = json.load(open(s.G["model"]))
    return [(i["name"], i["comp"], Matrix(i["M"])) for i in model["instances"] if i["comp"].startswith(start) or i["name"].startswith(start)]


def books(s, at, wide, r):
    """A row of books as people put them back: most upright, some lying, one leaning, and a gap where one is being read"""
    inks = getattr(s, "INKS", None) or [
        cloth(s, f"book {k}", c)
        for k, c in enumerate(
            ((0.55, 0.47, 0.35), (0.20, 0.25, 0.27), (0.35, 0.17, 0.11), (0.29, 0.33, 0.25), (0.66, 0.62, 0.53), (0.13, 0.13, 0.13), (0.48, 0.35, 0.17))
        )
    ]
    s.INKS = inks
    x = 0.01
    while x < wide - 0.05:
        k = r.random()
        if k < 0.10:
            x += r.uniform(0.05, 0.16)
        elif k < 0.20 and x < wide - 0.27:  # a few lie flat
            z = 0.0
            for _ in range(r.randint(2, 4)):
                t = r.uniform(0.018, 0.038)
                plank(
                    s,
                    "book",
                    (0.24 - r.uniform(0, 0.04), 0.17, t),
                    at @ T((x + 0.125, 0.15, z + t / 2)) @ Matrix.Rotation(r.uniform(-0.06, 0.06), 4, "Z"),
                    r.choice(inks),
                    0.0015,
                )
                z += t
            x += 0.26
        else:
            t, h, d = r.uniform(0.014, 0.040), r.uniform(0.17, 0.265), r.uniform(0.13, 0.19)
            plank(s, "book", (t, d, h), at @ T((x + t / 2, 0.06 + d / 2 + r.uniform(0, 0.02), h / 2)), r.choice(inks), 0.0015)
            x += t + 0.001


def lived_in(s):
    """The things people own. They are in no drawing, because they come with the family"""
    r = random.Random(4)
    for name, comp, at in places_of(s, "Shelves"):
        w = float(comp.split()[1]) / 100
        n = max(2, round(w / 0.62))
        e = (w - 0.028) / n
        basket = (1.18, 0)  # one open box, at the height of the hand; no vases that nobody would miss
        for z in (0.52, 0.86, 1.18, 1.48, 1.78):
            for k in range(n):
                if (z, k) != basket:
                    books(s, at @ T((e * k + 0.03, 0.02, z + 0.028)), e - 0.04, r)
                else:
                    p = at @ Vector((e * (k + 0.5), 0.16, z + 0.029))
                    s.whole("wicker_basket_01", *p, 0.075, 0.0, "LOD0")  # small enough for the shelf: a large one came out in the bath behind the wall
    towels = [cloth(s, f"towel {k}", c) for k, c in enumerate(((0.62, 0.58, 0.49), (0.33, 0.39, 0.38), (0.55, 0.42, 0.32)))]
    for name, comp, at in places_of(s, "Hooks"):
        w = float(comp.split()[1]) / 100
        if "entrance" in name:
            if "small" not in name:
                p = at @ Matrix.Translation((w * 0.25, 0.02, 0.0)) @ Matrix.Rotation(math.radians(82), 4, "X")
                for q in s.whole_at("fishermans_hat", p, 0.115):
                    s.col.objects.link(q)
            continue
        n = max(2, round(w / 0.16))
        for k in range(0, n, 2):
            towel(
                s,
                at @ T((w * (k + 0.5) / n, 0.062, 0.056)) @ Matrix.Rotation(math.pi, 4, "Z"),
                0.24,
                0.015,
                r.uniform(0.55, 0.75),
                r.choice(towels),
                k + int(at[1][3]),
            )
    for _, _, at in places_of(s, "Towel rail"):
        towel(s, at @ T((0.30, 0.012, 0.47)) @ Matrix.Rotation(math.pi, 4, "Z"), 0.42, 0.012, 0.40, towels[1], 2)
    for name, _, at in places_of(s, "Bedside"):
        z = 0.0
        for k in range(r.randint(1, 3)):
            t = r.uniform(0.014, 0.030)
            inks = getattr(s, "INKS", None) or towels
            plank(
                s,
                "book",
                (0.14, 0.205, t),
                at @ T((0.14 + r.uniform(-0.01, 0.01), 0.18, 0.48 + z + t / 2)) @ Matrix.Rotation(r.uniform(-0.3, 0.3), 4, "Z"),
                r.choice(inks),
                0.0015,
            )
            z += t
        p = at @ Vector((0.33, 0.15, 0.48))
        turned(
            s,
            "cup",
            [(0, 0), (0.030, 0), (0.037, 0.030), (0.038, 0.082), (0.0355, 0.082), (0.034, 0.032), (0.027, 0.006), (0, 0.006)],
            s.mat("stoneware by the bed", (0.55, 0.50, 0.42), rough=0.45),
            *p,
        )
    for name, _, at in places_of(s, "Car"):
        if name == "Car":
            p = at @ Vector((0.925, 2.3, 0))
            s.whole("covered_car", p.x, p.y, s.under(p.x, p.y)[2] or p.z, 1.46, math.atan2(at[1][0], at[0][0]), "LOD0")
    for start, thing, x, y, high, turn in (
        ("Bench at the door", "rubber_boots", 0.35, -0.22, 0.37, 0.3),
        ("Bench of the entrance", "rubber_boots", 0.30, -0.22, 0.37, 0.2),
        ("Heat pump for hot water, front", "wooden_broom", 0.0, 0.42, 1.40, 1.2),
    ):
        for _, _, at in places_of(s, start)[:1]:
            p = at @ Vector((x, y, 0))
            z = s.under(p.x, p.y)[2]
            if z is not None:
                s.whole(thing, p.x, p.y, z, high, turn, "LOD0")
    # somebody was called to dinner
    s.whole("football", 15.9, 48.0, s.under(15.9, 48.0)[2] or s.G["garden"], 0.22, 0.4, "LOD0")
    for _, _, at in places_of(s, "Kitchen island"):
        p = at @ Vector((0.42, 0.40, 0.90))
        plank(s, "bread board", (0.46, 0.27, 0.022), at @ T((0.42, 0.42, 0.911)) @ Matrix.Rotation(0.18, 4, "Z"), s.M["Timber"], 0.006)
        s.whole("bananas", p.x - 0.02, p.y, p.z + 0.022, 0.085, 0.8, "LOD0")
        q = at @ Vector((1.25, 0.50, 0.90))
        s.whole("wooden_bowl_02", *q, 0.085, 0.3, "LOD0")
        for k in range(7):
            a = k * 0.9
            s.whole("food_lime_01", q.x + 0.05 * math.cos(a) * (k > 0), q.y + 0.05 * math.sin(a) * (k > 0), q.z + 0.035 + 0.02 * (k % 2), 0.05, k, "LOD0")


def dunes(s):
    """What grows between the garden and the beach: beach almond, pandan, cabbage bush and vine, thick, and low where the house looks out. It belongs to everybody"""
    r = random.Random(11)
    deep = s.DEEP
    grow = lambda kind, x, y, h: s.plants.stand(s.col, kind, x, y, float(s.land(y)) - 0.05, h, r.uniform(0, 6.28), r.randrange(99))
    for _ in range(2600):
        x, y = r.uniform(-75, 95), deep + 1.2 + 74 * r.random() ** 0.75
        middle = abs(x - 9) < 12 + (y - deep) * 0.25
        d = math.sin(x * 0.11 + 1) + math.sin(y * 0.17 + x * 0.06) + r.gauss(0, 0.5)
        if d < (0.5 if middle else -0.9):
            if d > -0.6:
                grow("mat rush", x, y, r.uniform(0.35, 0.8))
            continue
        kind = r.choice(("beach cabbage", "beach cabbage", "hedge", "mat rush"))
        grow(kind, x, y, r.uniform(0.5, 1.1) if middle else r.uniform(0.9, 2.4))
    for _ in range(16):
        x, y = r.uniform(-60, 80), deep + r.uniform(8, 66)
        if abs(x - 9) > 9 + (y - deep) * 0.12:
            grow("pandanus", x, y, r.uniform(2.6, 4.6))
    for x, y, h, n in (
        (-9, 63, 5.2, 1),
        (-20, 58, 6.0, 3),
        (26, 62, 4.6, 2),
        (33, 57, 5.6, 1),
        (45, 64, 5.8, 3),
        (-34, 66, 6.4, 2),
        (27, 88, 4.2, 1),
        (-8, 100, 4.0, 2),
        (58, 60, 6.5, 1),
    ):
        s.whole(f"island_tree_0{n}", x, y, float(s.land(y)) - 0.1, h, r.uniform(0, 6.28), "LOD1")
    for x in (-8.5, -5.0, 1.5, 7.0, 19.0, 24.0, 29.0, 37.0):  # trees along the other side of the street give the evening its shade
        s.whole(f"island_tree_0{1 + int(abs(x)) % 3}", x, -15.5 - (x % 3), -0.05, 5.5 + x % 2.5, x, "LOD1")


def curtains(s):
    """Thin linen in front of the glass, drawn half aside"""
    m = cloth(s, "curtain", (0.80, 0.77, 0.70), 0.55)
    for x0, y0, x1, y1, z0, z1 in s.G["curtains"]:
        hanging(s, "curtain", x0, y0, x1, y1, z0 + 0.012, z1, m, max(5, int(math.dist((x0, y0), (x1, y1)) * 9)), 0.045)


def light(s, w, sky, stands_at, bright, sun):
    """A real sky, photographed, turned so that its sun stands where it stands at that hour (0: over the stream side, 90: over the sea, -90: over the street);
    and a sun of our own where the clouds of that sky hide it"""
    n, l = w.node_tree.nodes, w.node_tree.links
    e, co, mp = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    e.image = bpy.data.images.load(f"{s.AS}/tex/{sky}.hdr")
    there = json.load(open(f"{s.AS}/tex/skies.json"))[sky][0]
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(there - stands_at))
    l.new(co.outputs["Generated"], mp.inputs[0])
    l.new(mp.outputs[0], e.inputs[0])
    l.new(e.outputs[0], n["Background"].inputs[0])
    n["Background"].inputs[1].default_value = bright
    if sun:
        a = bpy.data.lights.new("sun", "SUN")
        a.energy, a.angle, a.color = sun[1], math.radians(0.7), sun[2]
        o = bpy.data.objects.new("sun", a)
        o.rotation_euler = Vector(sun[0]).normalized().to_track_quat("Z", "Y").to_euler()
        s.col.objects.link(o)


def dress(s, shot):
    furnish(s)
    pendants(s)
    curtains(s)
    table_for_dinner(s)
    dunes(s)
    left_behind(s)
    lived_in(s)
    lawn(s, s.eye)
