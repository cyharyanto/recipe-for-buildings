"""The plants of planting.py, leaf by leaf. A leaf lets light through, bends under its own weight, has a rib, and some are old and brown.

grow(kind) gives a few different ones of each kind, one unit high in metres as they grow; the caller scales them to the height of the plan."""

import math
import random

import bpy
import numpy as np

UP = np.array((0.0, 0.0, 1.0))


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


# ---- what leaves are made of
def leaf_stuff(name, dark, mid, young, glow, rough=0.36, veins=0.0, pleats=0.0, through=0.38):
    """A leaf: green that differs from leaf to leaf, a paler rib, veins, brown where it is old, and light that shines through"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b, out = n["Principled BSDF"], n["Material Output"]
    at, ob, uv, sep = n.new("ShaderNodeAttribute"), n.new("ShaderNodeObjectInfo"), n.new("ShaderNodeUVMap"), n.new("ShaderNodeSeparateXYZ")
    at.attribute_name = "tone"
    noise, co = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeTexCoord")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 9.0, 3.0
    l.new(co.outputs["Object"], noise.inputs["Vector"])

    def math_(op, a, c=None, d=None):
        q = n.new("ShaderNodeMath")
        q.operation = op
        for k, v in enumerate((a, c, d)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                q.inputs[k].default_value = v
            else:
                l.new(v, q.inputs[k])
        return q.outputs[0]

    vary = math_(
        "ADD", math_("MULTIPLY", math_("SUBTRACT", noise.outputs["Fac"], 0.5), 0.30), math_("MULTIPLY", math_("SUBTRACT", ob.outputs["Random"], 0.5), 0.16)
    )
    fac = math_("ADD", math_("MULTIPLY", at.outputs["Fac"], 0.5), vary)
    ramp = n.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, (*dark, 1)
    e[1].position, e[1].color = 1.0, (0.16, 0.095, 0.045, 1)
    for p, c in ((0.24, mid), (0.46, young), (0.62, (0.30, 0.22, 0.045)), (0.76, (0.33, 0.215, 0.105))):
        e.new(p).color = (*c, 1)
    l.new(fac, ramp.inputs[0])
    l.new(uv.outputs[0], sep.inputs[0])
    side = math_("ABSOLUTE", math_("SUBTRACT", sep.outputs[0], 0.5))
    rib = math_("LESS_THAN", side, 0.035)
    paler = n.new("ShaderNodeMix")
    paler.data_type = "RGBA"
    paler.inputs[7].default_value = (*(min(1, 1.9 * c + 0.03) for c in mid), 1)
    l.new(math_("MULTIPLY", rib, 0.55), paler.inputs[0])
    l.new(ramp.outputs[0], paler.inputs[6])
    l.new(paler.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if veins or pleats:
        wave = (
            math_("SINE", math_("MULTIPLY", math_("ADD", sep.outputs[1], math_("MULTIPLY", side, -0.55)), 6.283 * veins))
            if veins
            else math_("SINE", math_("MULTIPLY", sep.outputs[0], 6.283 * pleats))
        )
        bump = n.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = (0.22, 0.004) if veins else (0.55, 0.008)
        l.new(wave, bump.inputs["Height"])
        l.new(bump.outputs[0], b.inputs["Normal"])
    tr, mix = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
    tint = n.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MIX"
    tint.inputs[0].default_value = 0.6
    tint.inputs[7].default_value = (*glow, 1)
    l.new(paler.outputs[2], tint.inputs[6])
    l.new(tint.outputs[2], tr.inputs[0])
    mix.inputs[0].default_value = through
    l.new(b.outputs[0], mix.inputs[1])
    l.new(tr.outputs[0], mix.inputs[2])
    l.new(mix.outputs[0], out.inputs[0])
    return m


def plain(name, col, col2, rough=0.85, scale=14.0, rings=0.0):
    """Bark, stalks, flowers: two tones in patches, and rings where leaves once stood"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    co, noise, mix, bump = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMix"), n.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = scale, 6.0
    mix.data_type = "RGBA"
    mix.inputs[6].default_value, mix.inputs[7].default_value = (*col, 1), (*col2, 1)
    l.new(co.outputs["Object"], noise.inputs["Vector"])
    l.new(noise.outputs["Fac"], mix.inputs[0])
    l.new(mix.outputs[2], b.inputs["Base Color"])
    height = noise.outputs["Fac"]
    if rings:
        w = n.new("ShaderNodeTexWave")
        w.bands_direction = "Z"
        w.inputs["Scale"].default_value, w.inputs["Distortion"].default_value = rings, 1.2
        l.new(co.outputs["Object"], w.inputs["Vector"])
        height = w.outputs["Fac"]
    l.new(height, bump.inputs["Height"])
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.6, 0.012
    l.new(bump.outputs[0], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = rough
    return m


class Plant:
    def __init__(s, seed):
        s.r = np.random.default_rng(seed)
        s.v, s.f, s.m, s.t, s.uv, s.n = [], [], [], [], [], 0

    def _add(s, v, f, m, tone, uv):
        s.v.append(v.reshape(-1, 3))
        s.f.append(f + s.n)
        s.m.append(np.full(len(f), m))
        s.t.append(tone)
        s.uv.append(uv)
        s.n += len(s.v[-1])

    def leaves(s, base, way, side, long, wide, bend, tone, m=0, shape="strap", seg=8, half=1, fold=0.25, kink=None, wave=0.0, stalk=0.0):
        """Many leaves at once. way: where each sets out; bend: how far its own weight pulls it down; kink: where an old one has snapped; stalk: the part of it that is only a stalk"""
        N = len(base)
        base, d = np.broadcast_to(np.asarray(base, float), (N, 3)).copy(), unit(np.broadcast_to(np.asarray(way, float), (N, 3)).copy())
        long, wide, bend, tone = (np.broadcast_to(np.asarray(q, float), (N,)) for q in (long, wide, bend, tone))
        if side is None:
            flat = np.where(np.abs(d[:, 2:]) > 0.98, np.array((1.0, 0, 0)), d)
            side = np.cross(flat, UP)
        side = unit(np.asarray(side, float))
        cols = 2 * half + 1
        across = np.linspace(-1, 1, cols)
        rows, uvs, p = [], [], base
        phase = s.r.uniform(0, 6.283, N)
        for i in range(seg + 1):
            t = i / seg
            q = max(0.0, (t - stalk) / (1 - stalk)) if stalk else t
            w = dict(
                strap=min(1.0, 0.55 + 4 * q) * (1 - q**5) ** 0.8,
                lance=math.sin(math.pi * min(1, 0.03 + 0.97 * q) ** 0.8) ** 0.85,
                oval=math.sin(math.pi * min(1, 0.02 + 0.98 * q) ** 0.72) ** 0.55,
                spoon=math.sin(math.pi * min(1, 0.02 + 0.98 * q) ** 1.5) ** 0.7,
                wedge=min(1.0, 0.10 + 1.0 * q),
            )[shape]
            if stalk and t <= stalk:
                w = 0.0
            w = np.maximum(w * wide, 0.006 if stalk else 0.001) / 2
            sd = unit(side - d * (side * d).sum(1, keepdims=True))
            up = np.cross(sd, d)
            up = np.where(up[:, 2:] < 0, up, up)
            ruffle = wave * np.sin(phase + 26 * t)[:, None]
            rows.append(
                p[:, None]
                + sd[:, None] * (across * math.cos(fold))[None, :, None] * w[:, None, None]
                + up[:, None] * (np.abs(across) * math.sin(fold))[None, :, None] * w[:, None, None]
                + up[:, None] * (np.abs(across)[None] * ruffle)[..., None]
            )
            uvs.append(np.stack([np.broadcast_to((across + 1) / 2, (N, cols)), np.full((N, cols), t)], -1))
            pull = bend / seg * (0.4 + 1.2 * t)
            d = unit(d - UP * pull[:, None])
            if kink is not None:
                d = np.where((np.asarray(kink) == i)[:, None], unit(d * np.array((0.45, 0.45, 0)) - UP * 0.9), d)
            p = p + d * (long / seg)[:, None]
        v, uv = np.stack(rows, 1), np.stack(uvs, 1)  # leaf, row, column
        k = np.arange(N * (seg + 1) * cols).reshape(N, seg + 1, cols)
        f = np.stack([k[:, :-1, :-1], k[:, :-1, 1:], k[:, 1:, 1:], k[:, 1:, :-1]], -1).reshape(-1, 4)
        tip = np.linspace(0, 1, seg + 1)[None, :, None] ** 6 * 0.22
        s._add(v, f, m, (tone[:, None, None] + tip + np.zeros((N, seg + 1, cols))).reshape(-1), uv.reshape(-1, 2))

    def tube(s, pts, radii, m=1, n=9, tone=0.4):
        pts, radii = np.asarray(pts, float), np.asarray(radii, float)
        d = unit(np.gradient(pts, axis=0))
        a = unit(np.cross(d, np.array((0.31, 0.93, 0.17))))
        b = np.cross(d, a)
        q = np.linspace(0, 2 * np.pi, n, endpoint=False)
        v = pts[:, None] + radii[:, None, None] * (np.cos(q)[None, :, None] * a[:, None] + np.sin(q)[None, :, None] * b[:, None])
        i, j = np.meshgrid(np.arange(len(pts) - 1), np.arange(n), indexing="ij")
        k = lambda x, y: x * n + y % n
        f = np.stack([k(i, j), k(i, j + 1), k(i + 1, j + 1), k(i + 1, j)], -1).reshape(-1, 4)
        s._add(v, f, m, np.full(len(pts) * n, tone), np.stack([np.tile(q / 6.283, len(pts)), np.repeat(np.linspace(0, 1, len(pts)), n)], -1))

    def mesh(s, name, mats):
        v, f, m, t, uv = (np.concatenate(q) for q in (s.v, s.f, s.m, s.t, s.uv))
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v))
        me.vertices.foreach_set("co", v.astype(np.float32).ravel())
        me.loops.add(4 * len(f))
        me.loops.foreach_set("vertex_index", f.astype(np.int32).ravel())
        me.polygons.add(len(f))
        me.polygons.foreach_set("loop_start", np.arange(0, 4 * len(f), 4, dtype=np.int32))
        me.polygons.foreach_set("material_index", m.astype(np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
        for q in mats:
            me.materials.append(q)
        me.attributes.new("tone", "FLOAT", "POINT").data.foreach_set("value", t.astype(np.float32))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[f.ravel()].astype(np.float32).ravel())
        me.update()
        me.validate()
        return me


def spiral(n, start, stop, r, wobble=0.18):
    """Leaves as they follow each other around a stem: turned by the golden angle, the old ones low, the young ones upright"""
    az = np.arange(n) * 2.39996 + r.uniform(-wobble, wobble, n)
    el = np.linspace(start, stop, n) + r.uniform(-0.10, 0.10, n)
    return np.stack([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)], -1)


def line(a, b, sag=0.0, n=6):
    t = np.linspace(0, 1, n)[:, None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t + UP * (sag * 4 * t * (1 - t))


# ---- each kind
def pandanus(p):
    r = p.r
    top = 1.75
    p.tube(line((0, 0, 0.35), (0.10, 0.05, top)), np.linspace(0.075, 0.065, 6), 1, 12)
    for a in np.linspace(0, 6.283, 11, endpoint=False) + r.uniform(-0.2, 0.2, 11):  # stilts
        h, out = r.uniform(0.45, 1.0), r.uniform(0.26, 0.42)
        c = np.array((math.cos(a), math.sin(a), 0))
        p.tube([c * 0.05 + UP * h, c * out * 0.62 + UP * h * 0.62, c * out + UP * -0.05], (0.022, 0.024, 0.026), 1, 7)
    for a in np.array((0.4, 2.5, 4.5)) + r.uniform(-0.3, 0.3, 3):
        c = np.array((math.cos(a), math.sin(a), 0))
        s0, end = np.array((0.10, 0.05, top - 0.05)), np.array((0.10, 0.05, top)) + c * r.uniform(0.42, 0.6) + UP * r.uniform(0.45, 0.75)
        p.tube(line(s0, end, -0.06), np.linspace(0.055, 0.05, 6), 1, 10)
        n = 54
        way = spiral(n, 0.05, 1.45, r)
        old = np.arange(n) < 9
        kink = np.where((r.random(n) < 0.45) & ~old, r.integers(4, 9, n), -1)
        p.leaves(
            end + UP * np.linspace(-0.12, 0.16, n)[:, None],
            way,
            None,
            r.uniform(0.95, 1.30, n),
            0.062,
            np.where(old, 2.6, 0.75),
            np.where(old, r.uniform(1.4, 1.8, n), r.uniform(0.15, 0.75, n)),
            0,
            "strap",
            12,
            1,
            0.65,
            kink,
        )


def crinum(p):
    r, n = p.r, 21
    way = spiral(n, 0.45, 1.40, r)
    old = np.arange(n) < 2
    p.tube([(0, 0, 0), (0, 0, 0.16), (0, 0, 0.30)], (0.075, 0.062, 0.05), 2, 10)
    p.leaves(
        np.array((0, 0, 0.22)) + way * 0.03,
        way,
        None,
        r.uniform(0.85, 1.15, n),
        r.uniform(0.095, 0.13, n),
        r.uniform(0.9, 1.7, n),
        np.where(old, 1.35, r.uniform(0.25, 0.8, n)),
        0,
        "strap",
        11,
        1,
        0.38,
        np.where(r.random(n) < 0.15, 7, -1),
        0.004,
    )
    if r.random() < 0.6:  # a head of white, narrow flowers
        a = r.uniform(0, 6.28)
        top = np.array((0.20 * math.cos(a), 0.20 * math.sin(a), 1.0))
        p.tube(line((0, 0, 0.25), top), np.full(6, 0.013), 2, 7)
        for _ in range(14):
            w = unit(r.normal(0, 1, 3) + UP * 0.8)
            c = top + w * 0.10
            p.tube(line(top, c), np.full(6, 0.0025), 2, 4)
            k = np.arange(6) * 1.047
            u = unit(np.cross(w, UP + 0.01))
            q = unit(w * 0.5 + np.cos(k)[:, None] * u + np.sin(k)[:, None] * np.cross(w, u))
            p.leaves(np.tile(c, (6, 1)), q, None, 0.085, 0.011, 0.9, 0.2, 3, "lance", 4, 1, 0.1)


def ginger(p, many=(15, 21)):
    r = p.r
    for _ in range(r.integers(*many)):
        a, out, h = r.uniform(0, 6.28), 0.30 * math.sqrt(r.random()), r.uniform(1.0, 1.65)
        c = np.array((math.cos(a), math.sin(a), 0))
        lean = c * r.uniform(0.10, 0.38) + UP * h
        cane = line(c * out, c * out + lean, r.uniform(0.02, 0.09), 9)
        p.tube(cane, np.linspace(0.010, 0.004, 9), 2, 6)
        n = r.integers(11, 16)
        t = np.linspace(0.22, 1.0, n)
        at = np.stack([np.interp(t, np.linspace(0, 1, 9), cane[:, k]) for k in range(3)], -1)
        across = unit(np.cross(c + 1e-3, UP)) * np.where(np.arange(n) % 2, 1, -1)[:, None]
        way = across * 0.85 + UP * 0.42 + c * 0.25 + r.normal(0, 0.12, (n, 3))
        way[-1] = c * 0.3 + UP
        p.leaves(
            at,
            way,
            None,
            r.uniform(0.27, 0.40, n),
            r.uniform(0.055, 0.08, n),
            r.uniform(0.7, 1.5, n),
            r.uniform(0.2, 0.8, n) + 0.8 * (r.random(n) < 0.03),
            0,
            "lance",
            7,
            1,
            0.22,
        )


def cordyline(p):
    r = p.r
    for _ in range(r.integers(2, 5)):
        a, h = r.uniform(0, 6.28), r.uniform(0.75, 1.55)
        c = np.array((math.cos(a), math.sin(a), 0)) * 0.12
        cane = line(c, c * 2.4 + UP * h, 0.0, 6)
        p.tube(cane, np.linspace(0.014, 0.011, 6), 1, 7)
        n = 30
        way = spiral(n, -0.35, 1.35, r)
        p.leaves(
            cane[-1] - UP * np.linspace(0.42, 0.0, n)[:, None],
            way,
            None,
            r.uniform(0.38, 0.55, n),
            r.uniform(0.045, 0.07, n),
            r.uniform(0.7, 1.4, n),
            np.where(np.arange(n) < 3, 1.5, r.uniform(0.15, 0.8, n)),
            0,
            "lance",
            8,
            1,
            0.42,
            None,
            0.003,
            0.18,
        )


def proiphys(p):
    r, n = p.r, 13
    way = spiral(n, 0.75, 1.35, r)
    p.leaves(
        way * 0.02,
        way,
        None,
        r.uniform(0.50, 0.72, n),
        r.uniform(0.20, 0.27, n),
        r.uniform(1.1, 2.0, n),
        r.uniform(0.35, 0.95, n),
        0,
        "oval",
        14,
        2,
        0.16,
        None,
        0.004,
        0.52,
    )


def nest(p):
    r, n = p.r, 32
    way = spiral(n, 0.35, 1.30, r)
    old = np.arange(n) < 3
    p.leaves(
        way * np.array((0.06, 0.06, 0)),
        way,
        None,
        r.uniform(0.70, 1.05, n),
        r.uniform(0.10, 0.15, n),
        np.where(old, 2.4, r.uniform(0.5, 1.2, n)),
        np.where(old, 1.6, np.linspace(0.3, 0.95, n)),
        0,
        "lance",
        12,
        2,
        0.30,
        None,
        0.009,
    )


def weevil(p):
    r, n = p.r, 16
    way = spiral(n, 0.80, 1.40, r)
    p.leaves(
        way * 0.03,
        way,
        None,
        r.uniform(0.85, 1.2, n),
        r.uniform(0.10, 0.15, n),
        r.uniform(1.5, 2.6, n),
        r.uniform(0.25, 0.85, n),
        0,
        "lance",
        13,
        3,
        0.14,
        None,
        0.002,
        0.30,
    )


def rush_mat(p, n=170, long=(0.65, 1.0), wide=0.011, flowers=True):
    r = p.r
    a, el = r.uniform(0, 6.28, n), r.uniform(0.75, 1.5, n)
    way = np.stack([np.cos(a) * np.cos(el), np.sin(a) * np.cos(el), np.sin(el)], -1)
    base = np.stack([np.cos(a), np.sin(a), 0 * a], -1) * (0.09 * np.sqrt(r.random(n)))[:, None]
    p.leaves(
        base,
        way,
        None,
        r.uniform(*long, n),
        r.uniform(0.75, 1.25, n) * wide,
        r.uniform(0.9, 2.4, n),
        r.uniform(0.2, 0.8, n) + 1.0 * (r.random(n) < 0.08),
        0,
        "strap",
        8,
        1,
        0.45,
    )
    if flowers and r.random() < 0.5:
        for _ in range(5):
            a = r.uniform(0, 6.28)
            q = np.array((0.16 * math.cos(a), 0.16 * math.sin(a), r.uniform(0.45, 0.65)))
            p.tube(line((0, 0, 0), q, 0.03), np.full(6, 0.003), 2, 4, 1.2)


def flax(p):
    rush_mat(p, 46, (0.40, 0.62), 0.020, False)


def cabbage(p):
    r = p.r
    for _ in range(26):
        a, el = r.uniform(0, 6.28), r.uniform(0.35, 1.45)
        c = np.array((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * r.uniform(0.5, 0.85)
        p.tube(line(c * 0.05, c, 0.05), np.linspace(0.012, 0.007, 6), 1, 5)
        n = 15
        p.leaves(
            np.tile(c, (n, 1)),
            spiral(n, 0.05, 1.3, r),
            None,
            r.uniform(0.13, 0.19, n),
            r.uniform(0.055, 0.075, n),
            0.6,
            r.uniform(0.35, 1.0, n),
            0,
            "spoon",
            6,
            1,
            0.2,
        )


def glory(p):
    r = p.r
    for _ in range(9):
        a, x, pts = r.uniform(0, 6.28), np.array((0.0, 0.0, 0.02)), []
        for _ in range(14):
            pts.append(x.copy())
            a += r.normal(0, 0.35)
            x = x + np.array((math.cos(a), math.sin(a), 0)) * 0.062
        pts = np.array(pts)
        p.tube(pts, np.full(14, 0.003), 1, 4)
        n = 13
        k = np.where(np.arange(n) % 2, 1, -1)
        w = unit(np.gradient(pts, axis=0))[:n]
        sd = np.cross(w, UP) * k[:, None]
        p.leaves(
            pts[:n],
            sd * 0.5 + UP * 0.75,
            None,
            r.uniform(0.10, 0.14, n),
            r.uniform(0.06, 0.08, n),
            r.uniform(1.2, 2.2, n),
            r.uniform(0.35, 1.0, n),
            0,
            "oval",
            8,
            2,
            0.25,
            None,
            0,
            0.42,
        )
        if r.random() < 0.35:
            q = pts[r.integers(4, 12)] + UP * 0.07
            p.leaves(np.tile(q, (7, 1)), spiral(7, 0.7, 0.8, r), None, 0.035, 0.034, -0.4, 0.3, 3, "wedge", 3, 1, 0)


def violet(p):
    r, n = p.r, 70
    a, q = r.uniform(0, 6.28, n), np.sqrt(r.random(n)) * 0.17
    base = np.stack([np.cos(a) * q, np.sin(a) * q, 0 * a], -1)
    way = np.stack([r.normal(0, 0.5, n), r.normal(0, 0.5, n), np.ones(n)], -1)
    p.leaves(
        base,
        way,
        None,
        r.uniform(0.05, 0.085, n),
        r.uniform(0.028, 0.042, n),
        r.uniform(1.6, 3.0, n),
        r.uniform(0.2, 0.9, n),
        0,
        "oval",
        6,
        1,
        0.12,
        None,
        0,
        0.5,
    )


def fan_palm(p):
    r, n = p.r, 13
    p.tube([(0, 0, 0), (0, 0, 0.35), (0.01, 0, 0.7)], (0.045, 0.04, 0.045), 1, 10)
    for k, w in enumerate(spiral(n, 0.05, 1.35, r)):
        stem = np.array((0.01, 0, 0.55 + 0.012 * k))
        pts, d = [stem], w.copy()
        for _ in range(8):
            d = unit(d - UP * 0.055)
            pts.append(pts[-1] + d * r.uniform(0.95, 1.05) * 0.115)
        p.tube(pts, np.linspace(0.010, 0.006, 9), 2, 6)
        hub, sd = pts[-1], unit(np.cross(d, UP))
        up = np.cross(sd, d)
        face = unit(up * 0.86 + d * 0.5)  # the disc looks up and a little outwards
        x = unit(d - face * (d @ face))
        y = np.cross(face, x)
        m = 20
        a = np.linspace(-2.85, 2.85, m)
        way = np.cos(a)[:, None] * x + np.sin(a)[:, None] * y + face * 0.10
        tone = r.uniform(0.25, 0.7) if k else 1.35
        p.leaves(
            np.tile(hub, (m, 1)),
            way,
            -np.sin(a)[:, None] * x + np.cos(a)[:, None] * y,
            0.47 * (1 - 0.06 * np.abs(a) / 2.85),
            0.155,
            r.uniform(0.18, 0.45),
            tone + r.uniform(-0.05, 0.05, m),
            3,
            "wedge",
            6,
            2,
            0.12,
        )


def frond(p, start, way, long, n, leaflet, wide, sag, tone, m=0, lift=0.35, taper=0.75, seg=5):
    """A feather: a rib that bends, and leaflets on both sides of it"""
    pts, d, k = [np.asarray(start, float)], unit(np.asarray(way, float)), 18
    dirs = [d]
    for i in range(k):
        d = unit(d - UP * sag / k * (0.5 + i / k))
        pts.append(pts[-1] + d * long / k)
        dirs.append(d)
    pts, dirs = np.array(pts), np.array(dirs)
    p.tube(pts, np.linspace(0.020, 0.004, k + 1) * long / 2.6, 2, 6)
    t = np.linspace(0.16, 0.995, n)
    s_ = np.linspace(0, 1, k + 1)
    at, dr = (np.stack([np.interp(t, s_, q[:, j]) for j in range(3)], -1) for q in (pts, dirs))
    sd = unit(np.cross(dr, UP + 1e-4))
    up = np.cross(sd, dr)
    size = np.sin(np.pi * np.clip(0.10 + 0.82 * t, 0, 1)) ** taper
    r = p.r
    for q in (-1, 1):
        w = sd * q * 0.86 + dr * 0.48 + up * lift + r.normal(0, 0.05, (n, 3))
        p.leaves(at, w, dr, leaflet * size * r.uniform(0.92, 1.05, n), wide, r.uniform(0.7, 1.3, n), tone + r.uniform(-0.12, 0.12, n), m, "lance", seg, 1, 0.30)


def palm(p):
    r, h = p.r, 5.6
    lean = r.uniform(0.1, 0.45)
    a = r.uniform(0, 6.28)
    t = np.linspace(0, 1, 16)
    trunk = np.stack([math.cos(a) * lean * t**2, math.sin(a) * lean * t**2, h * t], -1)
    p.tube(trunk, 0.075 + 0.055 * np.exp(-t * 14) - 0.012 * t, 1, 14)
    top = trunk[-1]
    p.tube([top, top + UP * 0.35, top + UP * 0.8], (0.082, 0.075, 0.045), 2, 12)
    for k, w in enumerate(spiral(11, 0.10, 1.35, r)):
        frond(p, top + UP * (0.62 + 0.02 * k), w, r.uniform(2.1, 2.6), 58, 0.62, 0.042, 2.0, r.uniform(0.25, 0.6) if k else 1.3, 0, 0.18)
    frond(p, top + UP * 0.8, (0.05, 0.02, 1), 1.7, 30, 0.25, 0.03, 0.2, 0.85, 0, 0.1)


def tree_fern(p):
    r = p.r
    p.tube(line((0, 0, 0), (0.05, 0.02, 1.5), 0, 7), np.linspace(0.085, 0.07, 7), 1, 12)
    top = np.array((0.05, 0.02, 1.5))
    for k, w in enumerate(spiral(14, 0.15, 1.25, r)):
        pts, d, n = [top], w.copy(), 15
        dirs, long = [d], r.uniform(1.25, 1.65)
        for i in range(n):
            d = unit(d - UP * 0.115 * (0.4 + 1.3 * i / n))
            pts.append(pts[-1] + d * long / n)
            dirs.append(d)
        pts, dirs = np.array(pts), np.array(dirs)
        p.tube(pts, np.linspace(0.011, 0.002, n + 1), 1, 5)
        tone = r.uniform(0.35, 0.8)
        m = 24
        t, s_ = np.linspace(0.12, 0.98, m), np.linspace(0, 1, n + 1)
        at, dr = (np.stack([np.interp(t, s_, q[:, j]) for j in range(3)], -1) for q in (pts, dirs))
        sd = unit(np.cross(dr, UP + 1e-4))
        size = 0.42 * np.sin(np.pi * np.clip(0.14 + 0.82 * t, 0, 1)) ** 0.8
        for q in (-1, 1):
            w1 = unit(sd * q + dr * 0.30)
            for c in range(13):  # the small leaves of each side leaf
                f = (c + 0.6) / 13.5
                p1 = at + w1 * (size * f)[:, None] - UP * (0.22 * size * f * f)[:, None]
                for g in (-1, 1):
                    p.leaves(p1, dr * g + w1 * 0.35, w1, size * 0.17 * (1.08 - f) + 0.012, 0.017, 0.4, tone + 0.05 * g, 0, "lance", 2, 1, 0.1)


def shrub(p, n=4600, leaf=0.058):
    r = p.r
    c = np.stack([r.uniform(-0.3, 0.3, 10), r.uniform(-0.3, 0.3, 10), r.uniform(0.35, 0.8, 10)], -1)
    q = r.uniform(0.24, 0.38, 10)
    k = r.integers(0, 10, n)
    d = unit(r.normal(0, 1, (n, 3)) + UP * 0.35)
    at = c[k] + d * (q[k] * r.uniform(0.72, 1.04, n))[:, None]
    keep = at[:, 2] > 0.02
    at, d = at[keep], d[keep]
    n = len(at)
    p.leaves(
        at,
        d + r.normal(0, 0.55, (n, 3)),
        None,
        leaf * r.uniform(0.75, 1.4, n),
        leaf * 0.46,
        r.uniform(0.3, 1.0, n),
        np.clip(0.25 + 0.75 * (d[:, 2] > 0.55) * r.random(n) + r.uniform(-0.1, 0.25, n), 0, 1),
        0,
        "lance",
        4,
        1,
        0.3,
    )
    for j in range(10):
        p.tube(line((0, 0, 0), c[j], 0.03), np.linspace(0.012, 0.005, 6), 1, 5)


def gardenia(p, n=2600):
    """A slim small tree: glossy leaves in whorls on a narrow crown, a few white stars among them"""
    r = p.r
    m = 26
    z = r.uniform(0.32, 0.97, m)
    a, far = r.uniform(0, 6.283, m), (0.05 + 0.15 * np.sin(np.pi * (z - 0.25) / 0.80)) * r.uniform(0.5, 1.1, m)
    c = np.stack([far * np.cos(a), far * np.sin(a), z], -1)
    p.tube(line((0, 0, 0), (0.01, 0.0, 0.92), 0.02), np.linspace(0.014, 0.005, 6), 1, 7)
    for q in c:
        p.tube(line((0, 0, max(0.15, q[2] - 0.12)), q, 0.02), np.linspace(0.006, 0.003, 6), 1, 5)
    k = r.integers(0, m, n)
    d = unit(r.normal(0, 1, (n, 3)) + UP * 0.45)
    at = c[k] + d * (0.055 * r.uniform(0.3, 1.0, n))[:, None]
    p.leaves(at, d, None, r.uniform(0.034, 0.056, n), r.uniform(0.013, 0.018, n), r.uniform(0.2, 0.8, n), r.uniform(0.15, 0.8, n), 0, "lance", 5, 1, 0.2)
    for q in c[:9]:
        f, w = q + unit(q * (1, 1, 0.2)) * 0.06, unit(q * (1, 1, 0) + UP * 0.05)
        u = unit(np.cross(w, UP))
        b = np.arange(5) * 1.2566
        p.leaves(
            np.tile(f, (5, 1)), np.cos(b)[:, None] * u + np.sin(b)[:, None] * np.cross(w, u) + w * 0.3, None, 0.012, 0.006, 0.0, 0.2, 3, "spoon", 4, 1, 0.1
        )


def frangipani(p):
    r = p.r

    def go(q, d, long, rad, level):
        e = q + d * long
        p.tube(line(q, e, 0.03 * long), np.linspace(rad, rad * 0.80, 6), 1, 8)
        if level == 0:
            p.tube([e, e + d * 0.05], (rad * 0.8, rad * 0.45), 2, 7)
            n = 15
            p.leaves(
                e + d * np.linspace(-0.05, 0.04, n)[:, None],
                spiral(n, -0.05, 1.05, r),
                None,
                r.uniform(0.22, 0.33, n),
                r.uniform(0.065, 0.09, n),
                r.uniform(0.3, 0.9, n),
                r.uniform(0.2, 0.8, n) + 0.9 * (r.random(n) < 0.04),
                0,
                "lance",
                7,
                1,
                0.22,
                None,
                0,
                0.10,
            )
            if r.random() < 0.6:
                for _ in range(r.integers(4, 9)):
                    f = e + d * 0.10 + r.normal(0, 0.045, 3)
                    a = np.arange(5) * 1.2566 + r.uniform(0, 1)
                    w = unit(d + r.normal(0, 0.4, 3))
                    u = unit(np.cross(w, UP + 0.01))
                    way = np.cos(a)[:, None] * u + np.sin(a)[:, None] * np.cross(w, u) + w * 0.45
                    p.leaves(np.tile(f, (5, 1)), way, None, 0.042, 0.026, 0.0, 0.2, 3, "spoon", 4, 1, 0.15)
            return
        many, turn = (3 if level > 2 else 2), r.uniform(0, 6.28)
        for k in range(many):
            a = turn + 6.283 * k / many + r.uniform(-0.35, 0.35)
            out = np.array((math.cos(a), math.sin(a), 0))
            go(e, unit(d * 0.75 + out * r.uniform(0.50, 0.80) + UP * 0.25), long * r.uniform(0.66, 0.86), rad * 0.74, level - 1)

    go(np.zeros(3), unit(np.array((0.05, 0.04, 1.0))), 1.15, 0.095, 5)


def reeds(p):
    r, n = p.r, 46
    for _ in range(n):
        a, q, h = r.uniform(0, 6.28), 0.11 * math.sqrt(r.random()), r.uniform(0.45, 0.95)
        b = np.array((math.cos(a) * q, math.sin(a) * q, 0))
        p.tube(line(b, b * 1.7 + UP * h + r.normal(0, 0.03, 3), 0.0, 5), np.linspace(0.0045, 0.002, 5), 2, 5, r.uniform(0.3, 0.9))


STUFF = {}


def stuff():
    if not STUFF:
        STUFF.update(
            grey_green=leaf_stuff("pandan leaf", (0.040, 0.070, 0.020), (0.085, 0.130, 0.038), (0.155, 0.205, 0.060), (0.24, 0.32, 0.06), 0.42),
            deep=leaf_stuff("dark, glossy leaf", (0.014, 0.036, 0.010), (0.028, 0.068, 0.014), (0.075, 0.145, 0.026), (0.16, 0.30, 0.03), 0.27, veins=26),
            fresh=leaf_stuff(
                "fresh leaf", (0.030, 0.070, 0.014), (0.060, 0.125, 0.020), (0.130, 0.215, 0.032), (0.26, 0.42, 0.05), 0.34, veins=20, through=0.44
            ),
            pleated=leaf_stuff(
                "pleated leaf", (0.028, 0.064, 0.014), (0.052, 0.110, 0.020), (0.110, 0.185, 0.032), (0.24, 0.40, 0.05), 0.38, pleats=5, through=0.42
            ),
            fan=leaf_stuff(
                "leaf of the fan palm", (0.030, 0.072, 0.014), (0.058, 0.125, 0.020), (0.110, 0.195, 0.030), (0.28, 0.46, 0.05), 0.33, pleats=3, through=0.48
            ),
            feather=leaf_stuff("feather of a palm", (0.022, 0.052, 0.012), (0.045, 0.092, 0.018), (0.100, 0.165, 0.030), (0.20, 0.34, 0.04), 0.33),
            lace=leaf_stuff("leaf of a fern", (0.032, 0.076, 0.014), (0.062, 0.135, 0.022), (0.130, 0.225, 0.036), (0.26, 0.42, 0.05), 0.5),
            salt=leaf_stuff("leaf that stands salt", (0.055, 0.100, 0.026), (0.100, 0.170, 0.042), (0.175, 0.260, 0.066), (0.28, 0.42, 0.08), 0.30),
            bark=plain("grey bark", (0.21, 0.185, 0.150), (0.34, 0.31, 0.26), rings=2.2),
            stalk=plain("green stalk", (0.075, 0.125, 0.030), (0.120, 0.170, 0.050), 0.45),
            white=plain("white flower", (0.78, 0.77, 0.70), (0.86, 0.85, 0.80), 0.5),
            mauve=plain("mauve flower", (0.50, 0.24, 0.42), (0.62, 0.36, 0.54), 0.5),
        )
    return STUFF


MAKE = {  # kind: who makes it, of what, how many different ones
    "pandanus": (pandanus, ("grey_green", "bark", "stalk"), 2),
    "palm": (palm, ("feather", "bark", "stalk"), 3),
    "tree fern": (tree_fern, ("lace", "bark", "stalk"), 2),
    "fan palm": (fan_palm, ("deep", "bark", "stalk", "fan"), 3),
    "ginger": (ginger, ("deep", "bark", "stalk"), 4),
    "cordyline": (cordyline, ("fresh", "bark", "stalk"), 4),
    "swamp lily": (crinum, ("salt", "bark", "stalk", "white"), 4),
    "nest fern": (nest, ("fresh", "bark", "stalk"), 3),
    "Cardwell lily": (proiphys, ("fresh", "bark", "stalk"), 3),
    "weevil lily": (weevil, ("pleated", "bark", "stalk"), 3),
    "mat rush": (rush_mat, ("grey_green", "bark", "stalk"), 4),
    "flax lily": (flax, ("salt", "bark", "stalk"), 4),
    "beach cabbage": (cabbage, ("salt", "bark", "stalk"), 3),
    "morning glory": (glory, ("salt", "bark", "stalk", "mauve"), 4),
    "violet": (violet, ("fresh", "bark", "stalk"), 4),
    "frangipani": (frangipani, ("deep", "bark", "stalk", "white"), 3),
    "native gardenia": (gardenia, ("deep", "bark", "stalk", "white"), 2),
    "hedge": (shrub, ("deep", "bark", "stalk"), 5),
    "water chestnut": (reeds, ("fresh", "bark", "stalk"), 3),
}
GROWN = {}


def grow(kind):
    if kind not in GROWN:
        make, mats, many = MAKE[kind]
        got = []
        for k in range(many):
            p = Plant(100 * sorted(MAKE).index(kind) + k)
            make(p)
            me = p.mesh(kind, [stuff()[m] for m in mats])
            z = np.concatenate(p.v)[:, 2]
            got.append((me, float(np.percentile(z, 99.5))))
        GROWN[kind] = got
    return GROWN[kind]


def stand(col, kind, x, y, z, high, turn, which=None):
    """One plant of this kind, this high"""
    me, h = grow(kind)[(which if which is not None else random.randrange(99)) % MAKE[kind][2]]
    o = bpy.data.objects.new(kind, me)
    s = high / h if kind not in ("violet", "morning glory") else high / (0.08 if kind == "violet" else 0.12)
    o.location, o.scale, o.rotation_euler = (x, y, z), (s, s, s), (random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), turn)
    col.objects.link(o)
    return o
