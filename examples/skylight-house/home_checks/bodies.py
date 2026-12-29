"""Bodies are closed, share space only for a reason, and keep to their side of the border and off the lines of the plot."""

import re

import layers as ly
import numpy as np
from checking import Seen, check
from levels import BALCONY, BORDER, DEPTH, FRONT, GAP, WIDTH
from project import PLOT
from shapely.geometry import Polygon, box as rect
from shapely.ops import unary_union
from trimesh.path.polygons import projected
from trimesh.triangles import mass_properties

from .borders import near
from .view import CONFIGS, LEAVES

SERVICES = ly.numbers(ly.STORM, ly.WASTE, ly.WATER, ly.GEAR, ly.LIGHT, ly.SWITCH, ly.POWER, ly.NET, ly.AIR)
SHELL = ly.numbers(ly.WALLS, ly.CEIL, ly.FLOOR, ly.LAND, ly.ROOF, ly.STORM, ly.RAIN)
RAFT = ("Pelat rakit", "Rusuk rakit")
LEAST = 0.02  # litres that count


def whole(shape):
    """An outline without its holes: what is open inside a building is covered all the same"""
    return unary_union([Polygon(q.exterior) for q in (shape.geoms if hasattr(shape, "geoms") else [shape])])


def meant(a, b):
    """Why two bodies may share space, or None"""
    for s, t in ((a, b), (b, a)):
        pipe = s.name.startswith(("Pipa", "Kabel", "Saluran udara", "Selongsong", "Rak kabel", "Sambungan"))
        if pipe and t.layer in SHELL:
            return "a pipe or cable goes through a wall, a ceiling or the ground"
        if pipe and t.name.startswith(RAFT):
            return "a pipe goes through the raft in a sleeve"
        if (
            pipe
            and t.name.startswith(("Pipa", "Kabel", "Saluran", "Selongsong", "Rak", "Keran", "Sambungan"))
            and re.sub(r" \d+$", "", s.name) == re.sub(r" \d+$", "", t.name)
        ):
            return "pipes of the same kind meet"
        if s.name.startswith(("Keran henti", "Meter air")) and t.name.startswith(("Pipa", "Sambungan")):
            return "a valve sits in its pipe"
        if s.name.startswith(("Sambungan", "Rak kabel", "Kabel")) and t.name.startswith(("Sambungan", "Rak kabel", "Kabel")):
            return "cables lie on a tray"
        if s.name.startswith(("Bak ", "Tangki septik")) and (t.layer in SHELL or t.name.startswith("Pipa")):
            return "a pit in the ground takes pipes in"
        if s.name.endswith(LEAVES):
            return "a leaf moves; its way is tested as a space"
        if " plate" in s.name and t.layer in ly.numbers(ly.WALLS, ly.FIT):
            return "a plate let into the wall holds the rail"
        if pipe and t.name.startswith(("Panel pipa", "Lemari pipa", "Tutup pipa")):
            return "a pipe goes through its cover"
        if " frame " in s.name and s.name.startswith("Papan pipa") and t.layer in ly.numbers(ly.FLOOR):
            return "a post stands on the raft, through the floor finish"
        if s.name.startswith("Selongsong") and t.name.startswith(("Pipa", "Saluran udara")):
            return "a pipe lies in its sleeve"
        if pipe and t.name.startswith("Papan pipa"):
            return "a pipe goes through its cover"
        if s.name.startswith("Tutup pembersih") and t.name.startswith("Pipa"):
            return "a lid for a rod sits on its pipe"
        if s.name.startswith("Alas") and t.layer in SHELL:
            return "a base stands in the ground"
    return None


@check("Every body is closed", serves=["files"])
def closed(home):
    for name in home.open_edges:
        yield f"{name} is open"
    empty = [s.name for s in home if mass_properties(s.mesh.triangles).volume < 1e-9]
    yield from (f"{n} has no volume" for n in empty)
    yield Seen(f"{len(home)} bodies")


@check("Bodies share space only for a reason", serves=["files", "real-use"])
def overlaps(home):
    pairs, known, seen = 0, set(), {}
    serves = {}  # pipes that end at a thing go into it
    lines = [s for s in home if s.name.startswith(("Pipa", "Kabel", "Saluran udara"))]
    for u in home.units:
        ends = {id(s) for s in lines if s.group == u["half"] and any(near(s, p, 0.12) for _, p in u["ports"])}
        for s in home.of(u) if ends else ():
            serves[id(s)] = ends
    part_of = {id(s): i for i, u in enumerate(home.units) for s in home.of(u) if not u["name"].startswith("Tangga")}
    for name in ("today", "left after the split", "right after the split"):
        S = home.config(name)
        lo, hi = np.array([s.lo for s in S]), np.array([s.hi for s in S])
        for i, a in enumerate(S):
            for j in np.nonzero(((lo[i + 1 :] < hi[i] - 5e-4) & (hi[i + 1 :] > lo[i] + 5e-4)).all(1))[0] + i + 1:
                b = S[int(j)]
                key = (id(a), id(b))
                if key in known:
                    continue
                known.add(key)
                pairs += 1
                why = (
                    "parts of one thing"
                    if part_of.get(id(a), -1) == part_of.get(id(b), -2)
                    else "a pipe or cable goes into the thing that it serves"
                    if id(b) in serves.get(id(a), ()) or id(a) in serves.get(id(b), ())
                    else meant(a, b)
                )
                if why:
                    seen[why] = seen.get(why, 0) + 1
                    continue
                if (home.body(a) ^ home.body(b)).volume() * 1000 > LEAST:
                    c = (home.body(a) ^ home.body(b)).bounding_box()
                    yield f"{name}: {a.group} {a.name} and {b.group} {b.name} share {(c[3] - c[0]) * 1000:.0f} x {(c[4] - c[1]) * 1000:.0f} x {(c[5] - c[2]) * 1000:.0f} mm at {c[0]:.2f}, {c[1]:.2f}, {c[2]:.2f}"
    yield Seen(f"{pairs} pairs that come close; meant: " + "; ".join(f"{v} {k}" for k, v in seen.items()))


@check("Each half stays on its side, and leaves the gap that an earthquake needs", serves=["split-on-the-border", "structure"])
def border(home):
    least = 9.0
    for s in home:
        if s.group not in "LR":
            continue
        a, b = (0.0, BORDER) if s.group == "L" else (BORDER, WIDTH)
        if s.lo[0] < a - 1e-4 or s.hi[0] > b + 1e-4:
            yield f"{s.group} {s.name} reaches x {s.lo[0]:.3f} to {s.hi[0]:.3f}, beyond its plot"
        if s.layer == ly.FRAME[:2] and s.lo[2] > 0.15 or (s.layer == ly.WALLS[:2]):
            gap = min(s.lo[0] - a, b - s.hi[0])
            least = min(least, gap)
            if gap < GAP - 1e-3:
                yield f"{s.group} {s.name} stands {gap * 1000:.0f} mm from the line, and needs {GAP * 1000:.0f}"
    for s in home:
        if s.group == "S" and s.layer not in (ly.SITE[:2], ly.LAND[:2], ly.COVER[:2], ly.TODAY[:2]):
            yield f"{s.name} belongs to neither half and stays there after the split"
    yield Seen(f"frame and walls stand at least {least * 1000:.0f} mm from every line")


@check("The home covers no more of the plot than allowed, and keeps the setback", serves=["plot"])
def plot(home):
    built, out = [], []
    for s in home:
        if s.group in "LR" and s.hi[2] > 2.5 and s.layer in ly.numbers(ly.FRAME, ly.WALLS):
            (built if s.hi[1] > FRONT + 0.05 or s.layer != ly.FRAME[:2] else out).append(s)
    area = whole(unary_union([projected(s.mesh, (0, 0, 1)).buffer(1e-4) for s in built])).intersection(rect(0, FRONT, WIDTH, DEPTH)).area
    share = area / (WIDTH * DEPTH)
    if share > PLOT["coverage_limit"]:
        yield f"{area:.1f} m2 are covered, {share:.1%} of the plot, and {PLOT['coverage_limit']:.0%} is the most"
    if FRONT - BALCONY >= PLOT["open_balcony_not_counted"]:
        yield f"the balcony hangs over by {FRONT - BALCONY:.2f} m, and from {PLOT['open_balcony_not_counted']} it counts"
    first = min(
        (s for s in home if s.group in "LR" and s.lo[2] > 0.6 and s.layer in ly.numbers(ly.FRAME, ly.WALLS, ly.OPEN, ly.ROOF, ly.RAIN, ly.SKIN)),
        key=lambda s: s.lo[1],
    )
    if first.lo[1] < PLOT["setback"] - 1e-3:
        yield f"{first.name} reaches y {first.lo[1]:.3f}, and nothing may be built before {PLOT['setback']}"
    yield Seen(f"{area:.1f} m2 covered, {share:.1%} of the plot; the house begins {first.lo[1]:.2f} m from the street")


@check("Floors and ceilings close every room, and no opening is left between two rooms", serves=["real-use", "files"])
def no_gaps(home):
    """What lies inside the walls is floor, wall or column. A slot of more than 10 mm is found; so is an opening in a wall with nothing in it."""
    import plan
    from levels import BACK as REAR
    from levels import F1, F2, IN, OUT, STAIR, x_of

    for name in CONFIGS:
        S = home.config(name)
        for h in sorted({s.group for s in S} & set("LR")):
            for floor, front in ((F1, plan.HOOD + 0.13), (F2, FRONT + 0.13)):
                xs = sorted((x_of(h, IN + 0.13), x_of(h, OUT - 0.13)))
                inside = rect(xs[0], front, xs[1], REAR - 0.13)
                for what, z0, z1, layers in (
                    ("floor", floor - 0.045, floor - 0.03, ly.numbers(ly.FLOOR, ly.WALLS, ly.FRAME, ly.TODAY, ly.AFTER, ly.STAIR, ly.FIT)),
                    ("ceiling", floor + 2.44, floor + 2.75, ly.numbers(ly.CEIL, ly.WALLS, ly.FRAME, ly.TODAY, ly.AFTER, ly.ROOF, ly.STAIR)),
                ):
                    here = [s for s in S if s.group == h and s.layer in layers and s.lo[2] < z1 and s.hi[2] > z0]
                    parts = []
                    for s in here:
                        if s.mesh.volume > 0.98 * float(np.prod(s.hi - s.lo)):
                            parts.append(rect(s.lo[0], s.lo[1], s.hi[0], s.hi[1]))
                        else:
                            cut = s.mesh.section(
                                plane_origin=[0, 0, min(max((z0 + z1) / 2, s.lo[2] + 1e-3), s.hi[2] - 1e-3) if what == "floor" else min(s.hi[2], z1) - 1e-3],
                                plane_normal=[0, 0, 1],
                            )
                            rings = [Polygon(r[:, :2]).buffer(0) for r in cut.discrete] if cut is not None else []
                            shape = Polygon()
                            for r in sorted(rings, key=lambda r: -r.area):
                                shape = shape.symmetric_difference(r)
                            parts.append(shape)
                    void = sorted((x_of(h, STAIR[0]), x_of(h, OUT)))
                    open_stair = rect(void[0], STAIR[1] - 0.06, void[1], STAIR[2] + 0.09)
                    left = inside.difference(unary_union(parts).buffer(0.005)).difference(open_stair).buffer(-0.005)
                    for q in left.geoms if hasattr(left, "geoms") else [left]:
                        if q.area > 1e-3:
                            b = q.bounds
                            yield f"{name}, {h}: no {what} at x {b[0]:.2f} to {b[2]:.2f}, y {b[1]:.2f} to {b[3]:.2f}, floor {floor}"
            for w in plan.WALLS:
                for o in w.openings:
                    if o.kind not in ("wardrobe", "window", "tall", "high") and not (o.kind == "gap" and name != "today"):
                        continue
                    floor = F1 if w.z[0] < 1 else F2
                    a, b = o.a + 0.05, o.b - 0.05
                    z0, z1 = floor + o.z0 + 0.05, min(floor + o.z1, w.z[1]) - 0.05
                    along = [(a + (b - a) * (i + 0.5) / 6) for i in range(6)]
                    for s_ in along:
                        u, y = (s_, None) if w.along == "u" else (None, s_)
                        x = sorted((x_of(h, u - 0.02), x_of(h, u + 0.02))) if u is not None else sorted((x_of(h, w.at[0]), x_of(h, w.at[1])))
                        box = (*x, *((w.at[0], w.at[1]) if y is None else (y - 0.02, y + 0.02)), (z0 + z1) / 2 - 0.02, (z0 + z1) / 2 + 0.02)
                        if not any(
                            home.shares(s, box) > 1e-6 for s in S if s.group == h and (s.lo < np.array(box[1::2])).all() and (s.hi > np.array(box[::2])).all()
                        ):
                            yield f"{name}, {h}: {o.name} in {w.name} stands open"
                            break
    yield Seen("both floors and both ceilings of every half, and every opening that is no door")


assert CONFIGS
