"""Writes design.json to a .skp with SketchUp's own library (SketchUpAPI.dll). Run with Windows Python.

usage: python write_skp.py <folder holding SketchUpAPI.dll> design.json out.skp
Saved in SketchUp 2017 format, which 2017 and every later version opens. Any call the library refuses stops the run,
so a file on disk means every solid, tag, material and scene was accepted. The file is then reopened and each solid's volume
is asked of the library, which only answers for a closed solid.
"""

import ctypes as C, json, os, sys

folder, src, out = sys.argv[1:4]
os.add_dll_directory(os.path.abspath(folder))
L = C.CDLL(os.path.join(os.path.abspath(folder), "SketchUpAPI.dll"))
IN = 1 / 0.0254
SU2017 = 10
V = C.c_void_p


class P3(C.Structure):
    _fields_ = [("x", C.c_double), ("y", C.c_double), ("z", C.c_double)]


class RGBA(C.Structure):
    _fields_ = [(k, C.c_ubyte) for k in "rgba"]


def su(fn, *a):
    r = getattr(L, fn)(*a)
    if r:
        raise SystemExit(f"{fn} refused with SUResult {r}")


def new(kind):
    r = V()
    su(f"SU{kind}Create", C.byref(r))
    return r


def got(fn, *a):
    r = V()
    su(fn, *a, C.byref(r))
    return r


def element(g):
    L.SUGroupToDrawingElement.restype = V
    return V(L.SUGroupToDrawingElement(g))


def faces(part):
    """Closed prism with every face turned outward."""
    v = part["vec"]
    newell = lambda q: [sum((a[(k + 1) % 3] - b[(k + 1) % 3]) * (a[(k + 2) % 3] + b[(k + 2) % 3]) for a, b in zip(q, q[1:] + q[:1])) for k in range(3)]
    along = lambda q: sum(n * d for n, d in zip(newell(q), v)) > 0
    outer = part["outline"] if along(part["outline"]) else part["outline"][::-1]
    holes = [h[::-1] if along(h) else h for h in part["holes"]]
    pts, caps0, caps1, sides = [], [], [], []
    for loop in [outer] + holes:
        i, n = len(pts), len(loop)
        pts += [tuple(p) for p in loop] + [tuple(a + b for a, b in zip(p, v)) for p in loop]
        caps0.append([i + k for k in range(n)][::-1])
        caps1.append([i + n + k for k in range(n)])
        sides += [[[i + k, i + (k + 1) % n, i + n + (k + 1) % n, i + n + k]] for k in range(n)]
    return pts, [caps0, caps1] + sides


def loop_input(ix):
    l = new("LoopInput")
    for i in ix:
        su("SULoopInputAddVertexIndex", l, C.c_size_t(i))
    return l


def group(parent, name):
    g = new("Group")
    su("SUEntitiesAddGroup", parent, g)
    su("SUGroupSetName", g, name.encode())
    return g, got("SUGroupGetEntities", g)


def write(d):
    m = new("Model")
    if d.get("note"):  # shown under Window > Model Info > File, and it travels with the file
        su("SUModelSetDescription", m, d["note"].encode())
    # Metres in the measurement box
    units = got("SUOptionsManagerGetOptionsProviderByName", got("SUModelGetOptionsManager", m), b"UnitsOptions")
    for key, val in (("LengthFormat", 0), ("LengthUnit", 4), ("LengthPrecision", 2)):
        t = new("TypedValue")
        su("SUTypedValueSetInt32", t, C.c_int32(val))
        su("SUOptionsProviderSetValue", units, key.encode(), t)
    tags, mats = {}, {}
    for n in d["tags"]:
        tags[n] = new("Layer")
        su("SULayerSetName", tags[n], n.encode())
    su("SUModelAddLayers", m, C.c_size_t(len(tags)), (V * len(tags))(*[t.value for t in tags.values()]))
    for n, (r, g, b, a) in d["materials"].items():
        x = mats[n] = new("Material")
        su("SUMaterialSetName", x, n.encode())
        su("SUMaterialSetColor", x, C.byref(RGBA(r, g, b, 255)))
        if a < 1:
            su("SUMaterialSetUseOpacity", x, C.c_bool(True))
            su("SUMaterialSetOpacity", x, C.c_double(a))
    su("SUModelAddMaterials", m, C.c_size_t(len(mats)), (V * len(mats))(*[x.value for x in mats.values()]))

    root, tops = got("SUModelGetEntities", m), {}

    def solid(where, p):
        g, ents = group(where, p["name"])
        if "tag" in p:  # inside a component nothing is tagged: the placed copy carries the tag
            su("SUDrawingElementSetLayer", element(g), tags[p["tag"]])
        su("SUDrawingElementSetMaterial", element(g), mats[p["material"]])
        pts, fs = faces(p)
        gi = new("GeometryInput")
        su("SUGeometryInputSetVertices", gi, C.c_size_t(len(pts)), (P3 * len(pts))(*[P3(*[c * IN for c in q]) for q in pts]))
        for f in fs:
            i = C.c_size_t()
            su("SUGeometryInputAddFace", gi, C.byref(loop_input(f[0])), C.byref(i))
            for h in f[1:]:
                su("SUGeometryInputFaceAddInnerLoop", gi, i, C.byref(loop_input(h)))
        su("SUEntitiesFill", ents, gi, C.c_bool(True))
        su("SUGeometryInputRelease", C.byref(gi))

    defs = {}

    def put(where, comp, M, name, tag=None):
        i = V()
        su("SUComponentDefinitionCreateInstance", defs[comp], C.byref(i))
        su("SUComponentInstanceSetTransform", i, C.byref((C.c_double * 16)(*[M[a][b] * (IN if b == 3 and a < 3 else 1) for b in range(4) for a in range(4)])))
        su("SUEntitiesAddInstance", where, i, None)
        su("SUComponentInstanceSetName", i, name.encode())
        if tag:
            L.SUComponentInstanceToDrawingElement.restype = V
            su("SUDrawingElementSetLayer", V(L.SUComponentInstanceToDrawingElement(i)), tags[tag])

    for c in d.get("components", []):  # listed so that a component comes after the ones it is made of
        x = defs[c["name"]] = new("ComponentDefinition")
        su("SUComponentDefinitionSetName", x, c["name"].encode())
        su("SUComponentDefinitionSetDescription", x, c["about"].encode())
        su("SUModelAddComponentDefinitions", m, C.c_size_t(1), (V * 1)(x.value))
        ents = got("SUComponentDefinitionGetEntities", x)
        for p in c["body"]:
            solid(ents, p)
        for k in c["children"]:
            put(ents, k["comp"], k["M"], k.get("name", k["comp"].split(",")[0]), k.get("tag"))
    for p in d["parts"]:
        if p["group"] not in tops:
            tops[p["group"]] = group(root, p["group"])[1]
        if "inst" not in p:
            solid(tops[p["group"]], p)
    for q in d.get("instances", []):
        put(tops[q["group"]], q["comp"], q["M"], q["name"], q["tag"])

    def camera(s):
        c = new("Camera")
        up = P3(0, 1, 0) if s["ortho"] else P3(0, 0, 1)
        su("SUCameraSetOrientation", c, C.byref(P3(*[q * IN for q in s["eye"]])), C.byref(P3(*[q * IN for q in s["target"]])), C.byref(up))
        if s["ortho"]:
            su("SUCameraSetPerspective", c, C.c_bool(False))
            su("SUCameraSetOrthographicFrustumHeight", c, C.c_double(s["ortho"] * IN))
        else:
            su("SUCameraSetPerspectiveFrustumFOV", c, C.c_double(35))
        return c

    def show(s):
        for n, t in tags.items():
            su("SULayerSetVisibility", t, C.c_bool(n in s["tags"]))
        su("SUModelSetCamera", m, C.byref(camera(s)))

    first = None
    for s in d["scenes"]:
        show(s)  # a scene keeps the model's state at the moment it is added
        sc = new("Scene")
        su("SUSceneSetName", sc, s["name"].encode())
        su("SUSceneSetCamera", sc, camera(s))
        su("SUSceneSetFlags", sc, C.c_uint32(1 | 32))  # keep camera and tag visibility only
        i = C.c_int()
        su("SUModelAddScene", m, C.c_int(-1), sc, C.byref(i))
        first = first or sc
    show(d["scenes"][0])
    su("SUModelSetActiveScene", m, first)
    su("SUModelSaveToFileWithVersion", m, out.encode(), C.c_int(SU2017))
    su("SUModelRelease", C.byref(m))


def reopen(expected):
    m, st = V(), C.c_int(-1)
    su("SUModelCreateFromFileWithStatus", C.byref(m), out.encode(), C.byref(st))
    ver = [C.c_int() for _ in range(3)]
    su("SUModelGetVersion", m, *[C.byref(v) for v in ver])
    unit = C.c_int()
    su("SUModelGetUnits", m, C.byref(unit))
    L.SUGroupToComponentInstance.restype = V

    def kids(e):
        n = C.c_size_t()
        su("SUEntitiesGetNumGroups", e, C.byref(n))
        a = (V * n.value)()
        su("SUEntitiesGetGroups", e, n, a, C.byref(n))
        return [V(x) for x in a]

    def inside(e):
        """Solids in a component copy, its own components included."""
        n = C.c_size_t()
        su("SUEntitiesGetNumInstances", e, C.byref(n))
        a = (V * max(1, n.value))()
        su("SUEntitiesGetInstances", e, n, a, C.byref(n))
        out = []
        for x in a[: n.value]:
            ents = got("SUComponentDefinitionGetEntities", got("SUComponentInstanceGetDefinition", V(x)))
            out += kids(ents) + inside(ents)
        return out

    solids = [s for top in kids(got("SUModelGetEntities", m)) for e in [got("SUGroupGetEntities", top)] for s in kids(e) + inside(e)]
    bad = 0
    for s in solids:
        vol = C.c_double()
        r = L.SUComponentInstanceComputeVolume(V(L.SUGroupToComponentInstance(s)), None, C.byref(vol))
        bad += bool(r) or vol.value <= 0
    print(
        f"SketchUp library reopened it: load status {st.value}, file version {'.'.join(str(v.value) for v in ver)}, "
        f"{len(solids)} solids, {bad} not closed, units {['inches', 'feet', 'mm', 'cm', 'metres'][unit.value]}"
    )
    su("SUModelRelease", C.byref(m))
    if bad or len(solids) != expected or st.value:
        raise SystemExit("FAILED on reopening")


L.SUInitialize()
d = json.load(open(src))
write(d)
reopen(len(d["parts"]))
L.SUTerminate()
