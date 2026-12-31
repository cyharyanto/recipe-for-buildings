"""Checks of the structure, measured on the finished model and on the model of the bars. None of them reads what the design meant.

  python3 -m structure.checks FOLDER/adults.json FOLDER/structure-bars.json [--planted] [--report FOLDER]

With --planted each check is given one fault that somebody could make, and has to notice it.
"""

import collections
import json
import pathlib
import re
import sys

import bar_clash
import held
import house
import through
import numpy as np
import plan as P
from shapely.geometry import Point, Polygon, box

from structure import calc
from structure import design as S
from structure import loads as L

OURS = ("12", "13", "14")


class Part:
    def __init__(s, p):
        s.p, s.name, s.tag, s.mat = p, p["name"], p["tag"], p["material"]
        o, v = np.array(p["outline"], float), np.array(p["vec"], float)
        s.pts = np.vstack([o, o + v])
        s.lo, s.hi = s.pts.min(0), s.pts.max(0)

    def plan(s):
        """Its shadow on the ground"""
        o, v = np.array(s.p["outline"], float), np.array(s.p["vec"], float)
        if abs(v[0]) + abs(v[1]) < 1e-9:
            return Polygon(o[:, :2], [np.array(h)[:, :2] for h in s.p["holes"]]).buffer(0)
        return Polygon(s.pts[:, :2]).convex_hull if len(s.pts) > 2 else box(*s.lo[:2], *s.hi[:2])


def meets(a, b, slack=0.0):
    return all(a.lo[k] - slack <= b.hi[k] and b.lo[k] - slack <= a.hi[k] for k in range(3))


def overlap(a, b, depth=0.006):
    return all(min(a.hi[k], b.hi[k]) - max(a.lo[k], b.lo[k]) > depth for k in range(3))


class Model:
    def __init__(s, data):
        s.data, s.parts = data, [Part(p) for p in data["parts"]]

    def named(s, pattern):
        r = re.compile(pattern)
        return [q for q in s.parts if r.match(q.name)]


# ------------------------------------------------------------------ the load has a way down
def posts_stand(m):
    """Every post of the home stands on a slab, a beam, a pad, a pile or a wall, through at most a tile bed"""
    carriers = m.named(
        r"(Lintel|Upstand|Steel stool|Suspended slab|Ground beam|Pile|Short pile|Plinth|Pad|Pile of the porch|Base |Footing beam|Granite pier|Bond beam|Steel frame)"
    )
    out, posts = [], m.named(r"(Post \d+$|Post of the (porch|landing|balcony|stair roof)|Steel post|Steel frame.*column)")
    for q in posts:
        x, y = (q.lo[:2] + q.hi[:2]) / 2
        under = [
            c
            for c in carriers
            if c is not q and c.lo[0] - 0.05 <= x <= c.hi[0] + 0.05 and c.lo[1] - 0.05 <= y <= c.hi[1] + 0.05 and c.lo[2] < q.lo[2] and c.hi[2] > q.lo[2] - 0.12
        ]
        others = [c for c in posts if c is not q and abs(c.hi[2] - q.lo[2]) < 0.15 and meets(c, q, 0.15)]
        if not under and not others:
            out.append(f"{q.name} at {x:.2f}, {y:.2f}: nothing under its foot at z = {q.lo[2]:.2f}")
    return out, len(posts)


def walls_on_beams(m):
    """Under every part of a heavy ground floor wall runs a ground beam"""
    beams = m.named(r"Ground beam")
    out, n = [], 0
    walls = [q for q in m.named(r"Wall \d+") if q.tag.startswith("03") and q.mat == "Stone" and q.lo[2] < 0.6]
    for w in walls:
        along = 0 if w.hi[0] - w.lo[0] > w.hi[1] - w.lo[1] else 1
        for t in np.arange(w.lo[along] + 0.12, w.hi[along] - 0.1, 0.25):
            x, y = (t, (w.lo[1] + w.hi[1]) / 2) if along == 0 else ((w.lo[0] + w.hi[0]) / 2, t)
            n += 1
            if not any(
                b.lo[0] - 0.12 <= x <= b.hi[0] + 0.12 and b.lo[1] - 0.12 <= y <= b.hi[1] + 0.12 and b.lo[2] < w.lo[2] and b.hi[2] > w.lo[2] - 0.45
                for b in beams
            ):
                out.append(f"{w.name} at {x:.2f}, {y:.2f}: no ground beam under it")
    return out[:20], n


def beams_on_piles(m):
    """No ground beam reaches further than 3.4 m between supports, or 1.4 m beyond the last one, unless it hangs into a crossing beam that has a pile near"""
    piles = m.named(r"(Concrete pile|Pile of the porch)")
    beams = m.named(r"Ground beam \d+$")
    out = []
    for b in beams:
        along = 0 if b.hi[0] - b.lo[0] > b.hi[1] - b.lo[1] else 1
        across = 1 - along
        mid = (b.lo[across] + b.hi[across]) / 2
        at = []
        for p in piles:
            c = (p.lo[:2] + p.hi[:2]) / 2
            if abs(c[across] - mid) < 0.45 and b.lo[along] - 0.3 <= c[along] <= b.hi[along] + 0.3 and b.lo[2] - 0.8 <= p.hi[2] <= b.hi[2]:
                at.append(c[along])
        for other in beams:  # a crossing beam carries it too
            o_along = 0 if other.hi[0] - other.lo[0] > other.hi[1] - other.lo[1] else 1
            if o_along == along:
                continue
            om = (other.lo[along] + other.hi[along]) / 2
            if b.lo[along] - 0.3 <= om <= b.hi[along] + 0.3 and other.lo[across] - 0.3 <= mid <= other.hi[across] + 0.3 and abs(other.hi[2] - b.hi[2]) < 0.8:
                q = np.array([om, mid] if along == 0 else [mid, om])
                if any(np.linalg.norm((p.lo[:2] + p.hi[:2]) / 2 - q) < 1.4 for p in piles):  # and only if that one stands near by itself
                    at.append(om)
        marks = [b.lo[along], *sorted(at), b.hi[along]]
        gaps = np.diff(marks)
        worst = max([*(gaps[1:-1] if len(gaps) > 2 else []), 0])
        if not at or worst > 3.4 or max(gaps[0], gaps[-1]) > 1.4:
            out.append(f"{b.name}: supports at {[round(float(v), 2) for v in sorted(at)]} of {b.lo[along]:.2f} .. {b.hi[along]:.2f}")
    return out, len(beams)


def lintels_over_openings(m):
    """Over every door, window and shutter in a wall of block or an outer stud wall there is a lintel or the beam of a steel frame"""
    walls = [q for q in m.named(r"(Wall \d+|Boards up)") if q.tag.startswith("03") and q.mat in ("Stone", "Wall")]
    over = m.named(r"(Lintel|Steel frame .*beam above|Steel channel|Bond beam|Top plate)")
    out, n = [], 0
    for d in m.parts:
        if not d.tag.startswith("04") or not re.search(r"(Door \d*|Glass door|Shutter|Front door)", d.name) or d.hi[2] - d.lo[2] < 0.5:
            continue
        along = 0 if d.hi[0] - d.lo[0] > d.hi[1] - d.lo[1] else 1
        c = (d.lo + d.hi) / 2
        host = [
            w
            for w in walls
            if (w.hi[along] - w.lo[along] > w.hi[1 - along] - w.lo[1 - along])
            and w.lo[1 - along] - 0.01 <= c[1 - along] <= w.hi[1 - along] + 0.01
            and w.lo[along] <= c[along] <= w.hi[along]
            and w.hi[2] > d.hi[2]
            and w.lo[2] < d.lo[2] + 0.3
        ]
        if not host:
            continue  # a screen or a gate in the open
        n += 1
        a, b = d.lo[along] + 0.03, d.hi[along] - 0.03
        found = any(
            q.lo[along] <= a
            and q.hi[along] >= b
            and q.lo[1 - along] - 0.12 <= c[1 - along] <= q.hi[1 - along] + 0.12
            and d.hi[2] - 0.08 <= q.lo[2] <= d.hi[2] + 0.55
            for q in over
        )
        if not found:
            out.append(f"{d.name} at {c[0]:.2f}, {c[1]:.2f}, head {d.hi[2]:.2f}: nothing over it")
    return out, n


def rafters_tied(m):
    """Every rafter is strapped to a wall, a plate, a ledger or a beam; one of up to 1.2 m may hang from the hip"""
    holds = m.named(r"(Bond beam|Top plate|Ledger|Valley board|Beam |Eave beam|Side beam|Outrigger|Wall \d+|Lintel|Boards up|Room for the machines)")
    by, hung = collections.defaultdict(list), collections.defaultdict(list)
    for q in m.named(r"(Strap|Hanger) of (rafter|truss top chord) "):
        g = re.match(r"(Strap|Hanger) of (rafter|truss top chord) (\d+)", q.name)
        (by if g[1] == "Strap" else hung)[g[3]].append(q)
    posted = collections.defaultdict(list)
    for q in m.named(r"Truss post of"):
        posted[q.name.split(",")[0].split()[-1]].append(q)
    near = lambda s, among: any(
        meets(s, h, 0.12)
        or (
            h.lo[0] - 0.12 <= (s.lo[0] + s.hi[0]) / 2 <= h.hi[0] + 0.12
            and h.lo[1] - 0.12 <= (s.lo[1] + s.hi[1]) / 2 <= h.hi[1] + 0.12
            and h.lo[2] <= s.hi[2] + 0.1
            and h.hi[2] >= s.lo[2] - 0.6
        )
        for h in among
    )
    out, rafters = [], m.named(r"(Rafter \d+|Truss top chord \d+)$")
    for r in rafters:
        k = r.name.split()[-1]
        long_ = max(r.hi[0] - r.lo[0], r.hi[1] - r.lo[1])
        good = [s for s in by[k] if near(s, holds)] or posted[k]
        out += [f"{s.name} at {((s.lo + s.hi) / 2).round(2).tolist()}: holds on to nothing" for s in by[k] if not near(s, holds)]
        if not good and (long_ > 1.25 or not hung[k]):
            out.append(f"{r.name} ({long_:.1f} m) is strapped to nothing that stands")
    return out[:30], len(rafters)


def joints_at_flush_beams(m):
    """Every member of the upper roof that meets a flush beam has a face hanger that touches both, a tail past a beam is tied over and through
    it, and both posts of the shutter beam have their base plate on the slab and their head strapped"""
    beams = m.named(r"(Eave beam|Side beam|Outrigger)")
    members = m.named(r"(Rafter|Truss top chord|Hip or ridge) \d+")
    out, n, sides = [], 0, collections.defaultdict(set)
    for q in members:
        label = re.sub(r"^Hip or ridge", "hip", q.name.split(",")[0]).replace("Rafter", "rafter").replace("Truss", "truss")
        for b in beams:
            if not meets(q, b, 0.025) or min(q.hi[2], b.hi[2]) - max(q.lo[2], b.lo[2]) < 0.072:
                continue
            flat = 0 if b.hi[0] - b.lo[0] < b.hi[1] - b.lo[1] else 1
            side = 1 if q.lo[flat] > b.lo[flat] + 0.02 else -1 if q.hi[flat] < b.hi[flat] - 0.02 else 0
            if side == 0 or not label.startswith(("rafter", "truss", "hip")):
                continue
            if label.startswith("hip") and not meets(q, b, 0.012):
                continue
            n += 1
            sides[label, b.name].add(side)
            held = [s for s in m.named(rf"Strap of {label}, face hanger .*side") if meets(s, q, 0.004) and meets(s, b, 0.004)]
            if not held:
                out.append(f"{q.name} at {b.name.lower()}: no face hanger touches both")
    for (label, beam), got in sides.items():
        if len(got) == 2:
            n += 1
            if len(m.named(rf"Tail tie of {label}, (strap|rod)")) < 2:
                out.append(f"{label} runs past {beam.lower()}: its tail is not tied")
    slab = m.named(r"Suspended slab")
    for k in (1, 2):
        n += 1
        post = m.named(rf"Post of the beam over the shutters {k}$")
        foot = m.named(rf"Base of the shutter post {k}, base plate")
        head = m.named(rf"Head of the shutter post {k}")
        if post and not (foot and any(meets(foot[0], s, 0.003) for s in slab)):
            out.append(f"post {k} of the shutter beam: no base plate on the slab")
        if post and len(head) < 2:
            out.append(f"post {k} of the shutter beam: its head is not strapped")
    return out[:30], n


def bridge_beams_deep(m):
    """Each beam of the bridge is nowhere shallower than the one calculated, however its underside is shaped"""
    out, beams = [], m.named(r"Bridge, beam")
    for q in beams:
        along = collections.defaultdict(list)
        for x, _, z in q.p["outline"]:
            along[round(x, 3)].append(z)
        least, x = min((max(z) - min(z), x) for x, z in along.items() if len(z) > 1)
        if least < S.BRIDGE_BEAM[1] - 0.005:
            out.append(f"{q.name}: {least * 1000:.0f} mm deep at x {x:.2f}, {S.BRIDGE_BEAM[1] * 1000:.0f} are calculated")
    return out, len(beams)


def shallow_beam(data):
    """The model with one more bridge beam whose underside is arched up to half its depth"""
    beam = next(p for p in data["parts"] if p["name"].startswith("Bridge, beam"))
    n = len(beam["outline"]) // 2
    ring = beam["outline"][:n] + [[x, y, max(z, beam["outline"][0][2] - 0.08)] for x, y, z in beam["outline"][n:]]
    return dict(data, parts=data["parts"] + [dict(beam, name="Bridge, beam planted", outline=ring)])


def level_in_slabs(m):
    """[(part, outside diameter, its points at the two ends inside the slab, the slab)] of every pipe and conduit that lies level in a suspended slab"""
    slabs, out = m.named(r"Suspended slab"), []
    for q in m.parts:
        if q.tag[:1] not in "23" or q.name.startswith("Sleeve ") or not re.search(r"\.\d+$|^Conduit ", q.name):
            continue
        o, v = np.array(q.p["outline"], float), np.array(q.p["vec"], float)
        a, long_ = o.mean(0), np.linalg.norm(v)
        wide = 2 * np.linalg.norm(o - a, axis=1).max()
        if len(o) < 4 or long_ < 0.02 or abs(v[2]) > 0.7 * long_ or wide > 0.25:
            continue
        run = a + v * np.linspace(0, 1, max(2, int(long_ / 0.01) + 1))[:, None]
        for s in slabs:
            inside = run[((run >= s.lo - 0.001) & (run <= s.hi + 0.001)).all(1) & (run[:, 2] < s.hi[2] - 0.005)]  # on the top is not in it
            if len(inside) > 1:
                out.append((q, wide, inside, s))
    return out


def pipes_leave_the_slab_whole(m):
    """A pipe lying in a suspended slab takes nothing that carries: a small one stays 50 under the top; one over 50 mm is at most 110, lies
    over a ground beam and across it for 0.45 at most, stays 80 under the top (the top bars and those of the beam), 0.25 clear of the next"""
    beams, got, out = m.named(r"Ground beam \d+$"), level_in_slabs(m), []
    wide_ones = []
    for q, wide, run, s in got:
        under = s.hi[2] - (run[:, 2].max() + wide / 2)
        where = f"{q.name}, {wide * 1000:.0f} mm in {s.name.lower()} at {run.mean(0).round(2).tolist()}"
        if wide <= 0.052:
            if under < 0.045:
                out.append(f"{where}: {under * 1000:.0f} under the top, the top bars lie there")
            continue
        wide_ones.append((q, wide, run))
        mid = run.mean(0)
        near = [b for b in beams if (mid[:2] >= b.lo[:2] - 0.2).all() and (mid[:2] <= b.hi[:2] + 0.2).all()]
        way = np.abs(run[-1] - run[0])
        across = any(way[1 if b.hi[0] - b.lo[0] > b.hi[1] - b.lo[1] else 0] >= 0.7 * np.linalg.norm(way[:2]) for b in near)
        wrong = [
            text
            for bad, text in (
                (wide > 0.112, "over 110 mm"),
                (under < 0.078, f"{under * 1000:.0f} under the top, 80 are asked"),
                (not near, "no beam under it"),
                (near and not across, "lies along the beam"),
                (np.linalg.norm(run[-1] - run[0]) > 0.46, f"{np.linalg.norm(run[-1] - run[0]):.2f} long in the slab"),
            )
            if bad
        ]
        if wrong:
            out.append(f"{where}: " + ", ".join(wrong))
    for i, (q, wide, run) in enumerate(wide_ones):
        for other, w2, run2 in wide_ones[i + 1 :]:
            gap = np.linalg.norm(run[:, None, :2] - run2[None, :, :2], axis=2).min() - (wide + w2) / 2
            if other.name.rsplit(".", 1)[0] != q.name.rsplit(".", 1)[0] and gap < 0.25:
                out.append(f"{q.name} and {other.name}: {max(gap, 0) * 1000:.0f} mm apart in the slab, 250 are asked")
    return out, len(got)


def pipe_in_the_top(data):
    """The model with one more pipe of 138 lying 20 under the top of a slab"""
    s = Part(next(p for p in data["parts"] if p["name"].startswith("Suspended slab")))
    x, y, z = (s.lo[0] + s.hi[0]) / 2, (s.lo[1] + s.hi[1]) / 2, s.hi[2] - 0.089
    ring = [[x, y + 0.069 * np.cos(t), z + 0.069 * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    pipe = dict(group="x", name="WS planted.1", tag="22 Waste", material="Pipe", outline=ring, holes=[], vec=[0.4, 0, 0])
    return dict(data, parts=data["parts"] + [pipe])


def sleeves_take_nothing(m):
    """No sleeve takes what carries: through a ground or bond beam upright up to 60 mm, level with 80 (bond beam 50) to top and bottom and a
    third of the depth at most; a footing beam 60 to its faces; a top plate 30 mm; a joist 60 to its edges"""
    by_name, out, n = collections.defaultdict(list), [], 0
    for q in m.parts:
        if not q.name.startswith("Sleeve "):
            by_name[q.name].append(q)
    for s in m.named(r"Sleeve \d+ for "):
        member = s.name.split(" through ")[1]
        if not member.startswith(("Ground beam", "Bond beam", "Footing beam", "Top plate", "Floor joist")):
            continue
        n += 1
        o, v = np.array(s.p["outline"], float), np.array(s.p["vec"], float)
        r = np.linalg.norm(o - o.mean(0), axis=1).max()
        c = o.mean(0) + v / 2
        got = by_name[member]
        b = min(got, key=lambda q: np.linalg.norm(np.maximum(0, np.maximum(q.lo - c, c - q.hi))))
        upright = abs(v[2]) > 0.8 * np.linalg.norm(v)
        edge = min(c[2] - b.lo[2], b.hi[2] - c[2]) - r
        third = 2 * r > (b.hi[2] - b.lo[2]) / 3
        if member.startswith(("Ground beam", "Bond beam")):
            need = 0.078 if member.startswith("Ground") else 0.048
            bad = 2 * r > 0.062 if upright else edge < need or third
        elif member.startswith("Footing beam"):
            bad = 2 * r > 0.062 if upright else edge < 0.058 or third
        elif member.startswith("Top plate"):
            bad = 2 * r > 0.031
        else:
            bad = edge < 0.058
        if bad:
            way = "upright" if upright else f"level, {edge * 1000:.0f} to a face"
            out.append(f"{s.name}: {2000 * r:.0f} mm, {way}")
    return out, n


def sleeve_at_the_face(data):
    """The model with one more sleeve of 93 lying at the bottom face of a ground beam"""
    b = next(p for p in data["parts"] if re.match(r"Ground beam \d+$", p["name"]))
    q = Part(b)
    x, y, z = (q.lo[0] + q.hi[0]) / 2, (q.lo[1] + q.hi[1]) / 2, q.lo[2] + 0.05
    ring = [[x + 0.047 * np.cos(t), y, z + 0.047 * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
    sleeve = dict(group="x", name=f"Sleeve 99999 for planted.1 through {b['name']}", tag="22 Waste", material="Pipe", outline=ring, holes=[], vec=[0, 0.3, 0])
    return dict(data, parts=data["parts"] + [sleeve])


def rods_reach(m):
    """Each tie-down rod runs from a slab or floor to a top plate or bond beam"""
    top = m.named(r"(Top plate|Bond beam|Lintel)")
    foot = m.named(r"(Upstand|Suspended slab|Ground beam|Floor )")
    out, rods = [], m.named(r"Tie-down rod")
    for r in rods:
        if not any(meets(r, t, 0.11) and t.hi[2] > r.hi[2] - 0.15 for t in top):
            out.append(f"{r.name}: its head is under no plate")
        if not any(meets(r, f, 0.11) and f.lo[2] <= r.lo[2] + 0.06 for f in foot):
            out.append(f"{r.name}: its foot holds in nothing")
    return out, len(rods)


def samples(q):
    """Points along the edges of a prism, so that a sloping member is judged where it is and not by its box"""
    o, v = np.array(q.p["outline"], float), np.array(q.p["vec"], float)
    ring = np.vstack([o, o[:1]])
    edge = np.vstack([a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.05)))[:, None] for a, b in zip(ring, ring[1:])])
    run = np.linspace(0, 1, max(2, int(np.linalg.norm(v) / 0.05)))
    return (edge[None, :, :] + run[:, None, None] * v).reshape(-1, 3)


def clear_of_rooms(m):
    """No member stands in the air of a room, or in a door or a window"""
    out = []
    ours = [(q, samples(q)) for q in m.parts if q.tag[:2] in OURS]

    def in_a_wall(pts):  # a room may have a wall inside it, such as the door part way along a way
        return any(
            (np.abs(pts[:, 1 if w.way == "x" else 0] - w.lo - w.t / 2) <= w.t / 2 + 0.006).all()
            and (pts[:, 0 if w.way == "x" else 1] > w.a - 0.1).all()
            and (pts[:, 0 if w.way == "x" else 1] < w.b + 0.1).all()
            for w in P.WALLS
        )

    for name, (x0, x1, y0, y1, floor) in P.ROOMS.items():
        lo, hi = np.array([x0 + 0.21, y0 + 0.21, floor + 0.04]), np.array([x1 - 0.21, y1 - 0.21, floor + 2.3])
        for q, pts in ours:
            if ((pts > lo) & (pts < hi)).all(1).any() and not in_a_wall(pts):
                out.append(f"{q.name} stands in {name}")
    doors = [q for q in m.parts if q.tag.startswith("04") and re.search(r"(Door \d*|Glass door|Front door)", q.name)]
    for d in doors:
        for q, pts in ours:
            if overlap(d, q, 0.012) and ((pts > d.lo + 0.012) & (pts < d.hi - 0.012)).all(1).any():
                out.append(f"{q.name} stands in {d.name}")
    return out[:25], len(ours)


# ------------------------------------------------------------------ the bars
def ceilings_whole(m):
    """Nothing of the roof framing comes below the top of a flat ceiling"""
    out, roof = [], [q for q in m.parts if q.tag[:2] == "14"]
    for q in roof:
        pts = samples(q)
        for name, (x0, x1, y0, y1, under) in house.FLAT.items():
            hit = (pts[:, 0] > x0 + 0.03) & (pts[:, 0] < x1 - 0.03) & (pts[:, 1] > y0 + 0.03) & (pts[:, 1] < y1 - 0.03)
            hit &= (pts[:, 2] < under + 0.078) & (pts[:, 2] > under - 1.0)
            if hit.any():
                out.append(f"{q.name} hangs {(under + 0.08 - pts[hit, 2].min()) * 1000:.0f} mm into the ceiling of {name}")
    return out, len(roof)


def channels_clear(m, bars):
    """The channels of the glass in the floors and beams meet no concrete of the structure by more than 6 mm, and no bar"""
    cuts = [q for q in m.parts if re.match(r"Channel of the glass", q.name)]
    ours = [q for q in m.parts if q.tag[:2] == "12"]
    out = []
    for c in cuts:
        hit = [q.name for q in ours if overlap(c, q, 0.006)]
        if hit:
            out.append(f"{c.name} is buried in {hit[0]}")
    lines = bar_lines(bars)
    for line in lines:
        pts = np.array(line["pts"])
        for a, b in zip(pts, pts[1:]):
            run = a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.02)))[:, None]
            for c in cuts:
                if ((run > c.lo - 0.004) & (run < c.hi + 0.004)).all(1).any():
                    out.append(f"{line['kind']} runs through {c.name}")
    return sorted(set(out)), len(cuts)


def one_place(m):
    """No member of the structure shares its place with anything else, but for the reasons that through.py allows"""
    got = through.faults(held.Solids(m.data))
    mine = [q for q in got if {q[4], q[5]} & {"12", "13", "14"}]
    out = [f"{q[0]} / {q[1]}: {q[2][0] * 1000:.0f} x {q[2][1] * 1000:.0f} x {q[2][2] * 1000:.0f} mm at {q[3].round(2).tolist()}" for q in mine]
    return out, sum(q.tag[:2] in ("12", "13", "14") for q in m.parts)


def bar_lines(bars):
    got = collections.OrderedDict()
    for p in bars.parts:
        if p.tag.startswith("S0"):
            continue
        g = re.match(r"(.*) N(\d+) (\d+)\.(\d+)$", p.name)
        o, v = np.array(p.p["outline"], float), np.array(p.p["vec"], float)
        a = o.mean(0)
        b = got.setdefault(g[3], dict(d=int(g[2]), pts=[tuple(a)], closed=False, kind=g[1], label="", member=""))
        b["pts"].append(tuple(a + v))
    return list(got.values())


def bars_apart(m, bars):
    """No two bars share space"""
    lines = bar_lines(bars)
    hit = bar_clash.find(lines, tol=0.0025)
    return [f"{a} and {b}: {v[0]} times, {v[1] * 1000:.0f} mm into each other at {v[2][2]}" for (a, b), v in list(hit.items())[:12]], len(lines)


class Solid:
    """A prism of concrete, asked how deep a point lies inside it"""

    def __init__(s, q):
        o, v = np.array(q.p["outline"], float), np.array(q.p["vec"], float)
        s.n = v / np.linalg.norm(v)
        s.length = np.linalg.norm(v)
        u = np.cross(s.n, [1, 0, 0] if abs(s.n[0]) < 0.9 else [0, 1, 0])
        s.u = u / np.linalg.norm(u)
        s.w = np.cross(s.n, s.u)
        s.base = o[0]
        flat = lambda r: [((p - s.base) @ s.u, (p - s.base) @ s.w) for p in np.array(r, float)]
        s.poly = Polygon(flat(o), [flat(h) for h in q.p["holes"]]).buffer(0)
        s.lo, s.hi = q.lo, q.hi
        # where the two ends of the prism are not square to its run (a sloping beam), heights are measured along the run at each point
        s.skew = np.array([(p - s.base) @ s.n for p in o])
        s.plane = np.linalg.lstsq(np.c_[np.array(flat(o)), np.ones(len(o))], s.skew, rcond=None)[0]

    def depth(s, p):
        r = p - s.base
        a, b = r @ s.u, r @ s.w
        start = s.plane @ [a, b, 1]
        t = r @ s.n - start
        if t < 0 or t > s.length:
            return -1.0
        pt = Point(a, b)
        if not s.poly.contains(pt):
            return -1.0
        return min(t, s.length - t, s.poly.boundary.distance(pt))


def bars_covered(m, bars):
    """Every bar lies inside concrete or grout, with at least 25 mm round it"""
    bodies = [q for q in bars.parts if q.tag.startswith("S0")]
    bodies += [
        q
        for q in m.parts
        if re.match(
            r"(Wall[ ,]|Garden wall|Low wall|Capping beam|Swimming pool, (shell|floor)|Rainwater tank|Room of the pond|Wall that holds|Seat wall|Bond beam|Lintel|Pier of)",
            q.name,
        )
    ]
    solids_ = [Solid(q) for q in bodies]
    cells = collections.defaultdict(list)
    for k, s_ in enumerate(solids_):
        for i in range(int(np.floor(s_.lo[0])), int(np.floor(s_.hi[0])) + 1):
            for j in range(int(np.floor(s_.lo[1])), int(np.floor(s_.hi[1])) + 1):
                cells[i, j].append(k)

    def inside(p):
        for k in cells.get((int(np.floor(p[0])), int(np.floor(p[1]))), []):
            s_ = solids_[k]
            if (p >= s_.lo - 1e-6).all() and (p <= s_.hi + 1e-6).all() and s_.depth(p) >= 0:
                return True
        return False

    out, n, bad = [], 0, collections.Counter()
    lines = bar_lines(bars)
    for line in lines:
        pts = np.array(line["pts"])
        for a, b in zip(pts, pts[1:]):
            L = np.linalg.norm(b - a)
            for t in np.linspace(0.03, 0.97, max(2, int(L / 0.6) + 1)):
                p = a + (b - a) * t
                n += 1
                need = line["d"] / 2000 + 0.025 - 0.005  # 25 mm, less 5 mm that a bar may be out of place
                # concrete all round: a step of that length each way, across the bar, ends inside some body (bodies that touch count as one)
                along = (b - a) / L
                u = np.cross(along, [0, 0, 1] if abs(along[2]) < 0.9 else [1, 0, 0])
                u /= np.linalg.norm(u)
                if not all(inside(p + need * v) for v in (u, -u, np.cross(along, u), -np.cross(along, u))):
                    bad[line["kind"]] += 1
                    if bad[line["kind"]] <= 2:
                        out.append(f"{line['kind']}: without cover at {p.round(3).tolist()}")
    if bad:
        out.append("points without cover by kind: " + ", ".join(f"{k} {v}" for k, v in bad.most_common()))
    return out, n


def piles_long_enough(m):
    """Each pile under the home, as long as it is built, carries its load in ground half as strong as assumed"""
    N = calc.pile_shares(calc.takedown())[0]
    weak = dict(pile_skin=L.V["pile_skin"] / 2, pile_end=L.V["pile_end"] / 2)
    out, piles = [], m.named(r"Concrete pile \d+$")
    for q in piles:
        k, length = int(q.name.split()[-1]), q.hi[2] - q.lo[2]
        load = N[k - 1][0] + calc.own_weight(length) + 0.7 * N[k - 1][1]
        holds = calc.pile_capacity(length, **weak)["push"]
        if load > holds:
            out.append(f"{q.name}: {length:.1f} m long carries {load:.0f} kN where weak ground holds {holds:.0f}")
    return out, len(piles)


def bracing_built(m, bars):
    """Every stretch of wall that the calculation braces with has its bars at both ends, or its steel panels along it"""
    uprights = [line for line in bar_lines(bars) if line["kind"] == "wall upright"]
    braced = sorted({(w[7], w[6]) for zone in calc.ZONES for w in calc.bracing_walls(zone) if w[6] != "ply"})
    out, n = [], 0
    for i, kind in braced:
        w = P.WALLS[i - 1]
        axis = 0 if w.way == "x" else 1
        for a, b in S.stretches(w):
            n += 1
            if kind == "block":
                dia = 20 if i in S.STRONG_ENDS else 16
                for end in (a, b):
                    c = S.centre_line(w)
                    got = sum(
                        1
                        for q in uprights
                        if q["d"] >= dia
                        and abs(q["pts"][0][1 - axis] - c) < 0.06
                        and abs(q["pts"][0][axis] - end) < 0.42
                        and abs(q["pts"][0][2] - w.floor) < 0.3
                    )
                    if got < 2:
                        out.append(f"wall {i}: {got} upright bars N{dia} at its end at {end:.2f}, two are counted on")
            elif b - a >= 0.9:
                posts = [q for q in m.named(rf"Steel bracing panel, wall {i}, \d+, post") if a - 0.01 < (q.lo[axis] + q.hi[axis]) / 2 < b + 0.01]
                wide = max((q.hi[axis] for q in posts), default=0) - min((q.lo[axis] for q in posts), default=0)
                if wide < b - a - 0.2:
                    out.append(f"wall {i}: panels over {wide:.2f} of the {b - a:.2f} m that are counted on")
    return out, n


CHECKS = [
    piles_long_enough,
    posts_stand,
    walls_on_beams,
    beams_on_piles,
    lintels_over_openings,
    rafters_tied,
    joints_at_flush_beams,
    rods_reach,
    bridge_beams_deep,
    pipes_leave_the_slab_whole,
    sleeves_take_nothing,
    clear_of_rooms,
    ceilings_whole,
    one_place,
]
BAR_CHECKS = [bars_apart, bars_covered, bracing_built, channels_clear]


def drop(data, pattern, k=1):
    r = re.compile(pattern)
    out, n = [], 0
    for p in data["parts"]:
        if n < k and r.match(p["name"]):
            n += 1
            continue
        out.append(p)
    assert n, f"nothing to drop for {pattern}"
    return dict(data, parts=out)


def moved(data, pattern, by):
    r = re.compile(pattern)
    out, done = [], False
    for p in data["parts"]:
        if not done and r.match(p["name"]):
            p = dict(p, outline=[[a + b for a, b in zip(q, by)] for q in p["outline"]])
            done = True
        out.append(p)
    assert done, pattern
    return dict(data, parts=out)


def rafter_into_a_room(data):
    """The model with one rafter that lies over a flat ceiling let down through it"""
    for p in data["parts"]:
        if re.match(r"Rafter \d+$", p["name"]):
            q = Part(p)
            x, y = (q.lo[0] + q.hi[0]) / 2, (q.lo[1] + q.hi[1]) / 2
            for x0, x1, y0, y1, under in house.FLAT.values():
                if x0 + 0.1 < x < x1 - 0.1 and y0 + 0.1 < y < y1 - 0.1:
                    return moved(data, re.escape(p["name"]) + "$", (0, 0, under - 0.2 - (q.lo[2] + q.hi[2]) / 2))
    raise AssertionError("no rafter over a flat ceiling")


def cut_longest(data):
    """The model with its longest pile under the home made 4 m long"""
    piles = [p for p in data["parts"] if re.match(r"Concrete pile \d+$", p["name"])]
    worst = max(piles, key=lambda p: abs(p["vec"][2]))
    top = max(worst["outline"][0][2], worst["outline"][0][2] + worst["vec"][2])
    short = dict(worst, outline=[[q[0], q[1], top - 4.0] for q in worst["outline"]], vec=[0, 0, 4.0])
    return dict(data, parts=[short if p is worst else p for p in data["parts"]])


def faults(model, bars):
    """(the check, what is wrong, the model, the bars)"""
    first = next(p for p in bars["parts"] if p["tag"].startswith("S2"))
    twin = dict(first, name="beam top N16 999999.1")
    pile = next(p for p in bars["parts"] if p["name"].startswith("pile N16"))
    stray = dict(pile, name="pile N16 999998.1", outline=[[q[0] + 0.3, q[1], q[2]] for q in pile["outline"]])
    return [
        (piles_long_enough, "the longest pile cut to 4 m", cut_longest(model), bars),
        (bracing_built, "a bracing panel left out", drop(model, r"Steel bracing panel, wall 13", 9), bars),
        (posts_stand, "a porch post moved 0.8 m off its pile", moved(model, r"Post of the porch 2", (0.8, 0.8, 0)), bars),
        (walls_on_beams, "a ground beam left out under a wall", drop(model, r"Ground beam \d+$", 6), bars),
        (beams_on_piles, "the piles of one line left out", drop(model, r"Concrete pile", 40), bars),
        (lintels_over_openings, "the lintels of the first walls left out", drop(model, r"(Lintel|Top plate, wall|Bond beam, wall)", 60), bars),
        (rafters_tied, "a strap left out", drop(model, r"Strap of", 12), bars),
        (joints_at_flush_beams, "a face hanger left out", drop(model, r"Strap of rafter \d+, face hanger", 4), bars),
        (joints_at_flush_beams, "a post of the shutter beam without its foot", drop(model, r"Base of the shutter post 2", 3), bars),
        (bridge_beams_deep, "a bridge beam arched thin in the middle", shallow_beam(model), bars),
        (pipes_leave_the_slab_whole, "a pipe of 138 lying 20 under the top of a slab", pipe_in_the_top(model), bars),
        (sleeves_take_nothing, "a sleeve of 93 at the bottom face of a ground beam", sleeve_at_the_face(model), bars),
        (rods_reach, "a rod that stops half way", moved(model, r"Tie-down rod", (0, 0, 1.0)), bars),
        (clear_of_rooms, "a steel post in the middle of the living room", moved(model, r"Steel post in the wall along the court", (2.0, 14.0, -0.7)), bars),
        (ceilings_whole, "a rafter let down into the rooms", rafter_into_a_room(model), bars),
        (channels_clear, "a channel sunk into a ground beam", moved(model, r"Channel of the glass, pool, left, bed", (0, 0, -0.2)), bars),
        (one_place, "a rafter that dips into what is below it", moved(model, r"Rafter \d+$", (0, 0, -0.15)), bars),
        (bars_apart, "the same bar laid twice", model, dict(bars, parts=bars["parts"] + [twin])),
        (bars_covered, "a cage of a pile 300 mm out of its pile", model, dict(bars, parts=bars["parts"] + [stray])),
    ]


def run(model, bars):
    m, b = Model(model), Model(bars)
    out = []
    for f in CHECKS:
        got, n = f(m)
        out.append((f.__doc__, n, got))
    for f in BAR_CHECKS:
        got, n = f(m, b)
        out.append((f.__doc__, n, got))
    return out


def main(args):
    files = [a for a in args if a.endswith(".json")]
    model, bars = (json.loads(pathlib.Path(f).read_text()) for f in files[:2])
    text = []
    if "--planted" in args:
        missed = 0
        for f, what, mm, bb in faults(model, bars):
            got, _ = f(Model(mm), Model(bb)) if f in BAR_CHECKS else f(Model(mm))
            clean, _ = f(Model(model), Model(bars)) if f in BAR_CHECKS else f(Model(model))
            ok = len(got) > len(clean)
            missed += not ok
            text.append(f"{'noticed' if ok else 'MISSED '} {f.__name__}: {what}")
        text.append(f"=> {len(text) - missed} planted faults noticed, {missed} missed")
        bad = missed
    else:
        bad = 0
        for doc, n, got in run(model, bars):
            text.append(f"{'ok ' if not got else 'NOT'} {doc} ({n} looked at)")
            text += [f"      {g}" for g in got[:8]] + ([f"      ... {len(got)} in all"] if len(got) > 8 else [])
            bad += bool(got)
        text.append(f"=> {len(CHECKS) + len(BAR_CHECKS)} checks of the structure, {bad} with a finding")
    print("\n".join(text))
    if "--report" in args:
        folder = pathlib.Path(args[args.index("--report") + 1]) / "reports"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / ("structure-checks-planted.txt" if "--planted" in args else "structure-checks.txt")).write_text("\n".join(text) + "\n")
    return bad


if __name__ == "__main__":
    raise SystemExit(bool(main(sys.argv[1:])))
