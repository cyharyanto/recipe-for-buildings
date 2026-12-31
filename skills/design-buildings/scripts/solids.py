"""Solids and reusable components of a building, in metres. Nothing here knows about SketchUp, a standard or a particular building.

A solid is a closed prism: an outline, holes in it, and the vector along which it runs. `parts` collects all of them, so that checks,
drawings and quantities see everything. A component is defined once and placed many times; the writer stores it as a SketchUp component.

A definition has solids of its own (body) and copies of other definitions (children). Names in the file: a solid of a placed
component is called "<name of the copy> <solid>", or just the name of the copy when the solid is called "body".
A definition whose name starts with "Structure" is a container: its members keep their own names and tags.
"""

import json
import pathlib

import numpy as np

parts = []


def as_text(model):
    """The model as JSON with a line for each solid, definition and copy, so that a change shows which of them it touched. Letters outside
    ASCII are escaped, because Python on Windows reads a file in another alphabet."""

    def dense(value):
        return json.dumps(value, separators=(",", ":"))

    def entry(value):
        return "[\n" + ",\n".join(map(dense, value)) + "\n]" if isinstance(value, (list, tuple)) and value else dense(value)

    return "{\n" + ",\n".join(f"{dense(key)}:{entry(value)}" for key, value in model.items()) + "\n}\n"


def write(file, model):
    pathlib.Path(file).write_text(as_text(model), encoding="ascii")


def prism(group, name, tag, mat, outline, vec, holes=()):
    parts.append(dict(group=group, name=name, tag=tag, material=mat, outline=tidy(outline), holes=[tidy(h) for h in holes], vec=vec))


def box(group, name, tag, mat, x0, x1, y0, y1, z0, z1):
    prism(group, name, tag, mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, z1 - z0))


def rect_xz(y, x0, x1, z0, z1):
    return [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]


def mirror(ps, group, width):
    """The same solids turned over about the middle of `width`, as another unit."""
    m = lambda p: (width - p[0], p[1], p[2])
    for p in ps:
        yield dict(
            p, group=group, outline=[m(q) for q in p["outline"]], holes=[[m(q) for q in h] for h in p["holes"]], vec=(-p["vec"][0], p["vec"][1], p["vec"][2])
        )


COMP, INST = {}, {}
CONTAINER = "Structure"


def tidy(ring):
    """The outline without points where it doubles back on itself. Cutting shapes out of each other leaves such spikes when two
    edges differ by a rounding error; extruded, a spike is a skin of no thickness that flickers over the piece beside it."""
    q = [np.asarray(p, float) for p in ring]
    k = 0
    while k < len(q) and len(q) > 3:
        a, b, c = q[k - 1], q[k], q[(k + 1) % len(q)]
        u, v = b - a, c - b
        lu, lv = np.linalg.norm(u), np.linalg.norm(v)
        if lu < 1e-5 or lv < 1e-5 or (u @ v < 0 and np.linalg.norm(np.cross(u, v)) / max(lu, lv) < 1e-4):
            q.pop(k)
            k = 0
        else:
            k += 1
    return [tuple(map(float, p)) for p in q]


def solid(name, mat, outline, vec, holes=(), tag=None):
    outline, holes = tidy(outline), [tidy(h) for h in holes]
    f = lambda q: [float(c) for c in q]
    s = dict(name=name, material=mat, outline=[f(q) for q in outline], vec=f(vec), holes=[[f(q) for q in h] for h in holes])
    return dict(s, tag=tag) if tag else s


def block(name, mat, x0, x1, y0, y1, z0, z1, tag=None):
    return solid(name, mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], (0, 0, z1 - z0), tag=tag)


def drum(name, mat, x, y, r, z0, z1, n=20):
    return solid(name, mat, [(x + r * np.cos(2 * np.pi * k / n), y + r * np.sin(2 * np.pi * k / n), z0) for k in range(n)], (0, 0, z1 - z0))


def side(name, mat, pts, x0, x1):
    return solid(name, mat, [(x0, y, z) for y, z in pts], (x1 - x0, 0, 0))  # outline in (y, z), run along x


def copy_of(comp, M=None, name=None, tag=None):
    return {k: v for k, v in dict(comp=comp, M=np.asarray(np.eye(4) if M is None else M, float).tolist(), name=name, tag=tag).items() if v is not None}


def alike(a, b):
    """Whether two components are the same thing: the same pieces, and every number within half a millimetre, since sizes are rounded."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(alike(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(map(alike, a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 5e-4
    return a == b


def define(name, body=(), children=(), about=""):
    """The component of that name, made once and used by every copy. A second shape under the same name would be lost without a word: whoever
    asked for it would get the first one. So it stops the build."""
    new = dict(name=name, about=about, body=list(body), children=list(children))
    old = COMP.setdefault(name, new)
    if old is not new and not (alike(old["body"], new["body"]) and alike(old["children"], new["children"])):
        raise ValueError(f"two different shapes are called {name!r}: say in the name what sets them apart, such as the size that differs")
    return name


def frame_to(o, ex=(1, 0, 0), ey=(0, 1, 0)):
    """Where a component's own origin, x axis and y axis go."""
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 3] = ex, ey, o
    return M


def flatten(comp, M, tag=None):
    d = COMP[comp]
    box_ = comp.startswith(CONTAINER)
    for p in d["body"]:
        at = lambda q: tuple((M @ np.append(q, 1))[:3])
        yield (
            p["name"],
            p.get("tag", tag),
            p["material"],
            [at(q) for q in p["outline"]],
            tuple(M[:3, :3] @ np.array(p["vec"])),
            [[at(q) for q in h] for h in p["holes"]],
        )
    for c in d["children"]:
        for n, t, *rest in flatten(c["comp"], M @ np.array(c["M"]), c.get("tag", tag)):
            yield (join(c["name"], n) if box_ else n), t, *rest


join = lambda a, b: a if b == "body" else f"{a} {b}"


def place(g, name, tag, comp, M=None):
    key = f"{g}|{name}"
    assert key not in INST, key
    M = np.asarray(np.eye(4) if M is None else M, float)
    INST[key] = dict(group=g, name=name, tag=tag, comp=comp, M=M.tolist())
    for n, t, m, o, v, h in flatten(comp, M, tag):
        prism(g, n if comp.startswith(CONTAINER) else join(name, n), t, m, o, v, h)
        parts[-1]["inst"] = key
