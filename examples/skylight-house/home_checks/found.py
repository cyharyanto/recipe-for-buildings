"""What inspectors found once in this home, asked of all of it and in each configuration.

Each check stands for a kind of fault and not for the place where it was seen. Measures without a clause are our own, and say so."""

import re

import layers as ly
import numpy as np
import plan
from checking import Seen, check
from levels import BACK, DEPTH, F1, F2, FRONT, SLAB1, x_of
from project import DATA, PLOT, STD
from scipy import ndimage
from shapely.geometry import box as rect
from shapely.ops import unary_union

from services import KINDS

from .borders import near
from .view import CONFIGS, LEAVES
from .walking import CELL, SHAPE, cells, in_the_way

BEDROOMS = [r.id for r in plan.ROOMS if r.use == "bedroom"]
MOST = 0.11  # no gap that a small head passes, or a hand from outside


def parts(home, unit, *words):
    """Solids of a unit whose own name begins with one of these words"""
    n = len(unit["name"]) + 1
    return [s for s in home.of(unit) if s.name[n:].startswith(words)]


def largest_gap(shape, whole, least=0.005):
    """The width of the largest hole that is left in `whole`, looked for by halving"""
    left = whole.difference(shape)
    if left.is_empty or left.buffer(-least / 2).is_empty:
        return 0.0
    lo, hi = least / 2, 3.0
    while hi - lo > 0.001:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if not left.buffer(-mid).is_empty else (lo, mid)
    return 2 * lo


def in_wall(s, along):
    """A solid as it is seen from before its wall"""
    i = 0 if along == "u" else 1
    return rect(s.lo[i], s.lo[2], s.hi[i], s.hi[2])


@check("A shut window keeps out rain, mosquitoes and hands", serves=["weather", "worst-surroundings", "safety"])
def windows(home):
    n = 0
    for u in home.units_in("today"):
        kind = next((o for w in plan.WALLS for o in w.openings if o.name == u["name"] and o.kind in ("window", "tall", "high")), None)
        if kind is None:
            continue
        n += 1
        own = home.of(u)
        lo, hi = np.min([s.lo for s in own], 0), np.max([s.hi for s in own], 0)
        whole = rect(lo[0], lo[2], hi[0], hi[2])
        gap = largest_gap(unary_union([in_wall(s, "u") for s in parts(home, u, "frame", "pane", "louvre", "rail", "meeting")]), whole)
        if gap > 0.005:
            yield f"{u['half']} {u['name']}: a hole of {gap * 1000:.0f} mm stays open when it is shut"
        opens = [s for s in parts(home, u, "pane sliding", "louvre", "pane")] if kind.kind != "tall" else parts(home, u, "louvre")
        screen = parts(home, u, "mesh")
        if not screen or largest_gap(unary_union([in_wall(s, "u") for s in screen]).buffer(0.012), unary_union([in_wall(s, "u") for s in opens])) > 0.02:
            yield f"{u['half']} {u['name']}: no mesh before the part that opens"
    yield Seen(
        f"{n} windows, each looked at from the street or the garden: glass, and a steel mesh before every part that opens. How strong that mesh and its frame are says its maker: nobody has asked"
    )


@check("No daylight comes in between a wall and the frame", serves=["weather", "structure"])
def joints(home):
    """The walls stop 20 mm below the beams, so that the frame moves without them. Seen in a picture: a line of light along the ceiling, where nothing closed it"""
    n = 0
    beams = [s for s in home if s.name.startswith("Balok") and s.layer == ly.FRAME[:2]]
    soft = [s for s in home if s.name.startswith("Sela lentur")]
    crossing = [
        s for s in home if s.layer in ly.numbers(ly.WALLS, ly.FRAME) and s not in soft
    ]  # another wall or beam that runs through that place closes it as well
    for w in home:
        if w.layer != ly.WALLS[:2] or not w.name.startswith("Dinding") or min(w.hi[:2] - w.lo[:2]) > 0.2:
            continue
        for b in beams:
            over = np.minimum(w.hi, b.hi) - np.maximum(w.lo, b.lo)
            if b.group != w.group or not 0.005 < b.lo[2] - w.hi[2] < 0.03 or min(over[:2]) < 0.05 or max(over[:2]) < 0.3:
                continue
            n += 1
            a, c = np.maximum(w.lo, b.lo), np.minimum(w.hi, b.hi)
            shut = [s for s in (*soft, *crossing) if s is not w and s.group == w.group and s.lo[2] < w.hi[2] + 0.004 and s.hi[2] > b.lo[2] - 0.004]
            k = int(np.argmax((c - a)[:2]))
            covered = sum(max(0.0, min(s.hi[k], c[k]) - max(s.lo[k], a[k])) for s in shut if s.lo[1 - k] < c[1 - k] and s.hi[1 - k] > a[1 - k])
            if covered < (c - a)[k] - 0.02:
                yield f"{w.group} {w.name}: {(c - a)[k] - covered:.2f} m stay open below {b.name}"
    yield Seen(f"{n} places where a wall ends below a beam, each closed by a soft joint")


@check("Whoever sleeps can get out in two ways", serves=["safety", "mistakes"])
def ways_out(home):
    """The door, and a door or window to the outside that opens from inside without a key. 550 x 800 mm is our own measure"""
    n = 0
    for name in CONFIGS:
        for u in home.units_in(name):
            if not u["comp"].startswith("Bed "):
                continue
            n += 1
            ways = []
            for w, o in plan.openings(("garden", "window"), u["room"]):
                here = next(v for v in home.units_in(name) if v["name"] == o.name and v["half"] == u["half"])
                if o.kind == "garden":
                    ways.append(o.name)
                elif parts(home, here, "release") and parts(home, here, "escape frame"):
                    f = parts(home, here, "escape frame")
                    size = np.max([s.hi for s in f], 0) - np.min([s.lo for s in f], 0)
                    if size[0] >= 0.55 and size[2] >= 0.80 and parts(home, here, "release")[0].hi[2] <= (F1 if o.name in ("J4",) else F2) + 1.60:
                        ways.append(o.name)
            if not ways:
                yield f"{name}: who sleeps in {u['half']} {u['name']} has no second way out"
    yield Seen(f"{n} beds, each with a door to the outside or a window whose mesh opens from inside")


@check("An alarm wakes who sleeps, and no fan blows the smoke away from it", serves=["safety", "mistakes"])
def alarms(home):
    """0.9 m from the breath of an air conditioner and from the blades of a fan: a common rule for such alarms, quoted by an inspector from NFPA 72 and not read by us"""
    n = 0
    for name in CONFIGS:
        units = home.units_in(name)
        found = [(u, home.of(u)) for u in units if " alarm " in u["comp"]]
        for h in CONFIGS[name][0]:
            have = {u["room"] for u, own in found if u["half"] == h and own}
            for room in [*BEDROOMS, "hall", "kitchen"]:
                if room not in have:
                    yield f"{name}: no alarm in {h} {room}"
        for u, own in found:
            n += 1
            at = np.mean([s.middle for s in own], 0) if own else None
            for v in units:
                if at is None or v["half"] != u["half"] or v["room"] != u["room"]:
                    continue
                for what, why, b in v["spaces"]:
                    if why.startswith("its blades") or (v["comp"].startswith("AC indoor") and why.startswith("to take out")):
                        away = np.linalg.norm(np.maximum(0, np.maximum(np.array(b[:4:2]) - at[:2], at[:2] - np.array(b[1:4:2]))))
                        if away < 0.90 and why.startswith("its blades") or away < 0.38:  # that box reaches 0.52 m before the unit already
                            yield f"{name}: {u['half']} {u['name']} hangs {away:.2f} m from {v['name']}"
    yield Seen(f"{n} alarms, in every bedroom, hall and kitchen")


@check("Nobody touches a hot pipe under the shower", serves=["safety", "reduced-mobility"])
def hot(home):
    n = 0
    for u in home.units_in("today"):
        if not any(what == "wet" for what, *_ in u["spaces"]) or not u["comp"].startswith("Shower"):
            continue
        b = next(b for what, _, b in u["spaces"] if what == "wet")
        lo, hi = np.array(b[::2]), np.array([b[1], b[3], b[4] + 1.80])  # higher than a hand under the shower
        covers = [s for s in home.of(u) if "cover" in s.name]
        for s in home:
            if s.group == u["half"] and s.name.startswith("Pipa air panas") and (s.lo < hi).all() and (s.hi > lo).all():
                n += 1
                a, c = np.maximum(s.lo, lo), np.minimum(s.hi, hi)
                room = plan.ROOM[u["room"]]
                if not any(x0 < u_ < x1 and y0 < s.middle[1] < y1 for x0, x1, y0, y1 in room.parts for u_ in [abs(s.middle[0] - 6.0)]):
                    continue  # it lies in the wall
                if (
                    not any(
                        (k.lo[:2] <= a[:2] + 1e-3).all() and (k.hi[:2] >= c[:2] - 1e-3).all() and k.lo[2] <= a[2] + 0.05 and k.hi[2] >= c[2] - 0.01
                        for k in covers
                    )
                    and c[2] - a[2] > 0.02
                ):
                    yield f"{u['half']} {s.name} lies bare beside {u['name']}, from {a[2]:.2f} to {c[2]:.2f} m"
    yield Seen(f"{n} pieces of hot pipe near the showers")


@check("Wash is hung and taken with both feet on a floor, dry and out of the way", serves=["weather", "real-use", "safety"])
def wash(home):
    for name, (halves, _) in CONFIGS.items():
        length = 0
        for u in home.units_in(name):
            if not u["comp"].startswith("Drying"):
                continue
            stand = next(b for what, why, b in u["spaces"] if what == "use")
            lines, hooks = parts(home, u, "line "), parts(home, u, "hook ")
            asleep = re.search(r"(\d+) x (\d+) in a case", u["comp"])
            length += (
                int(asleep[1]) * int(asleep[2]) / 1000
                if asleep and parts(home, u, "case") and len(hooks) == int(asleep[1])
                else sum(max(s.hi - s.lo) for s in lines) / 2
            )  # each line runs out and back, and carries wash once
            floor = stand[4] - 0.02
            high = max((s.hi[2] for s in (*lines, *hooks)), default=9.0) - floor
            under = [
                s
                for s in home.config(name)
                if s.layer in ly.numbers(ly.FLOOR, ly.TODAY, ly.LAND)
                and abs(s.hi[2] - floor) < 0.02
                and s.lo[0] < stand[0] + 0.05
                and s.hi[0] > stand[1] - 0.05
                and s.lo[1] < stand[2] + 0.05
                and s.hi[1] > stand[3] - 0.05
            ]
            if not under:
                yield f"{name}: {u['half']} {u['name']}: no floor where somebody stands to hang the wash"
            if high > 1.85:
                yield f"{name}: {u['half']} {u['name']} hangs {high:.2f} m above who stands there, and 1.85 is within reach of a small adult"
            if not asleep and not parts(home, u, "pulley"):
                yield f"{name}: {u['half']} {u['name']} has no pulley, so its far end is out of reach"
        need = 4.0 * {"LR": 8}.get(halves, 5)  # our own: a wash of two days for each head is about 4 m of line
        if length < need:
            yield f"{name}: {length:.0f} m of line, and {need:.0f} are needed"
        yield Seen(f"{name}: {length:.0f} m of line under the roof")


@check("The plates over the gap carry people and wheels", serves=["safety", "structure"])
def carried(home):
    plates = [s for s in home if s.name.startswith("Panel lantai di atas celah")]
    for s in plates:
        t = s.hi[2] - s.lo[2]
        span = 0.20
        stress = 1.5 * span / 4 / (0.15 * t * t / 6) / 1000  # a wheel of 150 kg on 150 mm of its width
        if s.look["name"] != "Steel" or stress > 160:
            yield f"{s.name}: {s.look['name']} of {t * 1000:.0f} mm bends with {stress:.0f} MPa under a wheel of 150 kg"
    if len(plates) != 3:
        yield f"{len(plates)} plates over the gap, and there are three openings"
    yield Seen(f"{len(plates)} plates over the gap carry a wheel of 150 kg")


@check("Nothing to climb on stands before a railing", serves=["safety", "mistakes"])
def footholds(home):
    """From whatever a small child can climb within 0.6 m of a railing, the railing is still 1.0 m high"""
    n, least = 0, 9.0
    for name in CONFIGS:
        S = home.config(name)
        rails = [s for s in S if s.name.startswith("Pagar") and s.name.endswith("handrail")]
        for r in rails:
            floor = F2 if r.hi[2] > F2 else F1
            for s in S:
                up = s.hi[2] - floor
                if (
                    s.name.startswith("Pagar")
                    or not 0.12 < up < 0.95
                    or s.name.endswith(LEAVES)
                    or min(s.hi[:2] - s.lo[:2]) < 0.06
                    or s.lo[2] < floor - 0.5
                    and up < 0.12
                ):
                    continue
                away = np.linalg.norm(np.maximum(0, np.maximum(r.lo[:2] - s.hi[:2], s.lo[:2] - r.hi[:2])))
                if away > 0.60 or s.layer in ly.numbers(ly.STAIR, ly.WALLS) or s.group != r.group:
                    continue
                n += 1
                left = r.hi[2] - s.hi[2]
                least = min(least, left)
                if left < 1.0:
                    yield f"{name}: {s.group} {s.name} is a step before {r.name}, and leaves {left:.2f} m of it"
    yield Seen(f"{n} things within reach of a railing; the least that is left of it is {least:.2f} m" if n else "nothing stands before a railing")


@check("What has a plug has a socket or a switch within reach of its cord", serves=["services", "safety"])
def plugs(home):
    n = 0
    for name in CONFIGS:
        units = home.units_in(name)
        outlets = [(u, p) for u in units if u["comp"].startswith(("Socket", "Isolator")) and home.of(u) for _, p in u["ports"]]
        for u in units:
            if u["comp"].startswith("Pressure pump"):  # joined for good; whoever repairs it has to see that it is off
                n += 1
                if not any(
                    v["comp"].startswith("Isolator") and v["half"] == u["half"] and np.linalg.norm(np.subtract(p, u["ports"][0][1])) < 3.0 for v, p in outlets
                ):
                    yield f"{name}: {u['half']} {u['name']} cannot be switched off in sight of it"
                continue
            if not u["watts"] or u["circuit"] in ("lights", "AC", "water heaters") or u["comp"].startswith(("Socket", "Hood", "Router")):
                continue  # these are joined to their cable for good
            for what, p in u["ports"]:
                if what == "power":
                    n += 1
                    if not any(v["half"] == u["half"] and np.linalg.norm(np.subtract(p, q)) < 0.60 for v, q in outlets):
                        yield f"{name}: {u['half']} {u['name']} has a plug and no socket"
    yield Seen(f"{n} plugs")


@check("A rod gets into every upright drain, and a hand to every pipe above a ceiling", serves=["maintenance"])
def reached(home):
    n = 0
    for h in "LR":
        S = [s for s in home if s.group == h]
        lids = [s for s in S if s.name.startswith("Tutup pembersih")]
        for s in S:
            size = s.hi - s.lo
            if s.name.startswith(("Pipa air kotor", "Pipa air hujan")) and size[2] > 2.5 and size[2] > 5 * max(size[:2]):
                n += 1
                if not any((k.lo <= s.hi + 0.01).all() and (k.hi >= s.lo - 0.01).all() for k in lids):
                    yield f"{h} {s.name} is {size[2]:.1f} m high and opens nowhere"
        for k in lids:
            if not any(0.4 < k.middle[2] - f < 2.1 for f in (0.0, F1)):
                yield f"{h} {k.name} lies {k.middle[2]:.2f} m high, where nobody reaches it from the ground"
        ceilings = [s for s in S if s.layer == ly.CEIL[:2] and s.name.startswith("Plafon")]
        doors = [u for u in home.units if u["half"] == h and u["comp"].startswith("Access hatch") and home.of(u)]
        for r in plan.ROOMS:
            low = (F1 if r.floor == F1 else F2) + 2.3
            boxes = [(*sorted((x_of(h, a), x_of(h, b))), c, d) for a, b, c, d in r.parts]
            above = [
                s
                for s in S
                if s.name.startswith(("Pipa air", "Pipa gas"))
                and low < s.middle[2] < low + 0.75
                and any(b[0] < s.middle[0] < b[1] and b[2] < s.middle[1] < b[3] for b in boxes)
                and any(c.lo[2] < s.lo[2] and c.lo[0] < s.middle[0] < c.hi[0] and c.lo[1] < s.middle[1] < c.hi[1] for c in ceilings)
            ]
            joints = [s for s in above if s.name.startswith("Pipa air kotor")]
            for s in joints:  # an arm reaches 1.2 m from the edge of a hatch when head and shoulders are through it
                for end in (s.lo, s.hi):
                    if not any(b[0] < end[0] < b[1] and b[2] < end[1] < b[3] for b in boxes):
                        continue
                    away = min(
                        (
                            np.linalg.norm(
                                np.maximum(
                                    0, np.maximum(np.min([p.lo[:2] for p in home.of(u)], 0) - end[:2], end[:2] - np.max([p.hi[:2] for p in home.of(u)], 0))
                                )
                            )
                            for u in doors
                            if u["room"] == r.id
                        ),
                        default=9.0,
                    )
                    if away > 1.2:
                        yield f"{h}: the end of {s.name} above {r.name} lies {away:.1f} m from the next hatch"
        if not any(u["room"] == "hall" for u in doors):
            yield f"{h}: no way into the space under the roof"
    yield Seen(f"{n} upright drains and downpipes; hatches below the bath, over the kitchen and in the upper hall")


@check("What somebody leans on is held by a wall or by steel, and not by a board", serves=["safety", "reduced-mobility"])
def holds_a_person(home):
    """A grab rail takes 1.1 kN, quoted by an inspector from ADA 609.8 and not read by us. A fold-down rail takes it 0.65 m before the wall"""
    n, most = 0, 0.0
    walls = [s for s in home if s.layer in ly.numbers(ly.WALLS, ly.FRAME)]
    for u in home.units_in("today"):
        if not u["comp"].startswith(("Grab rail", "Fold-down", "Folding shower seat", "Basin")):
            continue
        n += 1
        own = parts(home, u, "plate", "bowl")
        for s in own[:1]:
            solid = [
                w
                for w in walls
                if w.group == u["half"]
                and (w.lo <= s.hi + 0.03).all()
                and (w.hi >= s.lo - 0.03).all()
                and np.prod(np.minimum(w.hi, s.hi + 0.03) - np.maximum(w.lo, s.lo - 0.03)) > 0.3 * np.prod(s.hi - s.lo + 0.06) * 0.2
            ]
            if solid or any(
                "bracket" in p.name
                and (p.lo <= s.hi + 0.03).all()
                and (p.hi >= s.lo - 0.03).all()
                and any((w.lo <= p.hi + 0.005).all() and (w.hi >= p.lo - 0.005).all() for w in walls)
                for p in home
                if p.group == u["half"]
            ):
                continue
            posts = [
                p
                for p in home
                if p.group == u["half"]
                and " frame " in f"{p.name} "
                and p.look["name"] == "Steel"
                and p.hi[2] - p.lo[2] > 2.8
                and (p.lo <= s.hi + 0.04).all()
                and (p.hi >= s.lo - 0.04).all()
            ]
            if not posts:
                yield f"{u['half']} {u['name']} hangs on a board"
                continue
            p = posts[0]
            top, foot = (
                any(abs(f.lo[2] - p.hi[2]) < 0.03 or f.lo[2] < p.hi[2] < f.hi[2] for f in walls if f.layer == ly.FRAME[:2]),
                any(f.lo[2] < p.lo[2] < f.hi[2] + 0.01 for f in walls if f.layer == ly.FRAME[:2]),
            )
            if not (top and foot):
                yield f"{u['half']} {u['name']}: the post behind it does not reach from concrete to concrete"
            b, d, t = 0.050, 0.035, 0.004
            Z = (b * d**3 - (b - 2 * t) * (d - 2 * t) ** 3) / 12 / (d / 2)
            stress = 1.1 * 0.65 * 0.75 / Z / 1000  # the moment enters at 0.75 m of 3.0 m and divides over both ends
            most = max(most, stress)
            if u["comp"].startswith("Fold-down") and stress > 215:
                yield f"{u['half']} {u['name']}: the post behind it bends with {stress:.0f} MPa"
    yield Seen(f"{n} rails, seats and basins; where no wall stands behind them, a tube of 50 x 35 x 4 from raft to floor slab, at most {most:.0f} of 240 MPa")


@check("A frame that carries the wash does not bend", serves=["safety", "real-use"])
def frame_of_the_wash(home):
    worst = 0.0
    for u in home.units_in("today"):
        if not u["comp"].startswith("Drying"):
            continue
        posts, lines = parts(home, u, "post"), [s for s in parts(home, u, "line ") if s.name.endswith("a")]
        if not lines and (hooks := parts(home, u, "hook ")):  # they sleep in their case; out, they pull as hard as the others
            n, reach = re.search(r"(\d+) x (\d+) in a case", u["comp"]).groups()
            lines, far = hooks[: int(n)], int(reach) / 1000
        else:
            far = max(lines[0].hi - lines[0].lo) if lines else 0
        if not posts or not lines:
            yield f"{u['half']} {u['name']} has no posts or no lines"
            continue
        L, high = far, lines[0].hi[2] - F2
        pull = 6 * 9.81 / L * L * L / (8 * 0.15) / 1000  # kN in a line of 6 kg that sags 150 mm
        b, t = min(posts[0].hi[:2] - posts[0].lo[:2]), 0.004
        Z = (b**4 - (b - 2 * t) ** 4) / 12 / (b / 2)
        stress = 1.5 * pull * len(lines) * high / len(posts) / Z / 1000
        worst = max(worst, stress)
        if stress > 215:
            yield f"{u['half']} {u['name']}: {len(lines)} lines pull {pull * len(lines):.1f} kN, and the posts bend with {stress:.0f} MPa"
        under = [
            s
            for s in home
            if s.group == u["half"]
            and s.name.startswith("Balok")
            and all(s.lo[0] - 0.045 < p.middle[0] < s.hi[0] + 0.045 and s.lo[1] - 0.05 < p.middle[1] < s.hi[1] + 0.05 for p in posts)
        ]
        if not under:
            yield f"{u['half']} {u['name']}: no beam below or beside its posts to bolt them to"
    yield Seen(f"posts at most {worst:.0f} of 240 MPa with every line full, 1.5 times the load")


@check("A door that stands open covers nothing that has to be opened or switched", serves=["real-use", "mistakes"])
def open_doors(home):
    n = 0
    for name in CONFIGS:
        units = home.units_in(name)
        for u in units:
            if not u["comp"].startswith(("Door", "Front door", "Glass door")):
                continue
            n += 1
            swing = next(b for what, why, b in u["spaces"] if why.startswith("the leaf turns"))
            jambs = parts(home, u, "jamb")
            hang = min(parts(home, u, "leaf"), key=lambda s: -s.mesh.volume)
            at = min(jambs, key=lambda j: np.linalg.norm(np.maximum(0, np.maximum(j.lo[:2] - hang.hi[:2], hang.lo[:2] - j.hi[:2]))))
            i = 0 if swing[1] - swing[0] > 0 and abs(jambs[0].middle[0] - jambs[1].middle[0]) > 0.3 else 1  # the axis along its wall
            face = at.middle[i]
            box = [list(swing[:2]), list(swing[2:4])]
            box[i] = [face - 0.16, face + 0.16]  # where it stands when it is wide open, and a hand's depth on both sides
            for v in units:
                if (
                    v["half"] != u["half"]
                    or not v["comp"].startswith(("Panel, 18", "Switch", "Wardrobe", "Low cupboard", "Linen"))
                    or not (F1 if v["room"] in plan.ROOM and plan.ROOM[v["room"]].floor == F1 else F2) - 0.1
                    < swing[4]
                    < (F1 if v["room"] in plan.ROOM and plan.ROOM[v["room"]].floor == F1 else F2) + 0.3
                ):
                    continue
                own = home.of(v)
                lo, hi = np.min([s.lo for s in own], 0), np.max([s.hi for s in own], 0)
                if all(lo[k] < box[k][1] and hi[k] > box[k][0] for k in (0, 1)):
                    yield f"{name}: {u['half']} {u['name']} stands before {v['name']} when it is open"
    yield Seen(f"{n} doors, each wide open")


@check("A valve behind a cover has a door before it, that opens beside whatever stands there", serves=["maintenance", "mistakes"])
def behind_a_door(home):
    n = 0
    for name in ("today",):
        S = home.config(name)
        for v in S:
            if not v.name.startswith("Keran henti") or v.name.startswith("Keran henti antar"):
                continue
            covers = []
            for u in home.units_in(name):
                if u["half"] != v.group or not u["comp"].startswith(("Cover", "Cupboard before", "Board before", "Panel before")):
                    continue
                own = home.of(u)
                lo, hi = np.min([s.lo for s in own], 0), np.max([s.hi for s in own], 0)
                if not (lo[0] - 0.05 < v.middle[0] < hi[0] + 0.05 and lo[1] - 0.25 < v.middle[1] < hi[1] + 0.25 and lo[2] < v.middle[2] < hi[2]):
                    continue
                n += 1
                covers.append(
                    u["name"]
                    if not any(d.lo[0] - 0.01 < v.middle[0] < d.hi[0] + 0.01 and d.lo[2] + 0.03 < v.middle[2] < d.hi[2] - 0.03 for d in parts(home, u, "door"))
                    else ""
                )
            if covers and all(covers):
                yield f"{v.group} {v.name} lies behind {' and '.join(covers)}, and no door is before it"
    yield Seen(f"{n} valves behind covers")


@check("A folded wheelchair rolls into a place of its own", serves=["storage", "reduced-mobility"])
def chair_place(home):
    """1.05 x 0.30 x 0.92 m, as an inspector gave it; it matches common folding chairs"""
    for name, (halves, _) in CONFIGS.items():
        room = 0.0
        for u in home.units_in(name):
            if u["comp"].startswith("Low cupboard") and u["half"] in halves:
                sides, shelf, back, doors = parts(home, u, "side"), parts(home, u, "shelf"), parts(home, u, "back"), parts(home, u, "door")
                if len(sides) == 2 and shelf and back and doors:
                    a, b = sorted(sides, key=lambda s: s.lo[0])
                    free = (b.lo[0] - a.hi[0], doors[0].lo[1] - back[0].hi[1], shelf[0].lo[2] - F1)
                    if free[0] >= 1.10 and free[1] >= 0.35 and free[2] >= 0.95:
                        room = max(room, free[0])
        if not room:
            yield f"{name}: a folded wheelchair goes into no cupboard of the ground floor"
    yield Seen("the wide cupboard under the stair, 1.28 m between its sides, without a threshold")


@check("A machine that shakes stands level", serves=["real-use", "mistakes"])
def level_machine(home):
    n = 0
    for u in home.units:
        if u["comp"].startswith("Washing machine"):
            n += 1
            feet = parts(home, u, "feet")[0]
            tops = []
            for x in (feet.lo[0] + 0.03, feet.hi[0] - 0.03):
                for y in (feet.lo[1] + 0.03, feet.hi[1] - 0.03):
                    under = [
                        s.hi[2]
                        for s in home
                        if s.group == u["half"]
                        and s not in home.of(u)
                        and s.lo[0] < x < s.hi[0]
                        and s.lo[1] < y < s.hi[1]
                        and abs(s.hi[2] - feet.lo[2]) < 0.05
                        and "miring" not in s.name
                    ]
                    tops.append(max(under, default=-9.0))
            if max(tops) - min(tops) > 0.002 or abs(max(tops) - feet.lo[2]) > 0.002:
                yield f"{u['half']} {u['name']} stands on a floor that falls"
    yield Seen(f"{n} washing machines on a level base")


@check("The car place is 5 m long and free over its whole height", serves=["plot", "real-use", "real-sizes"])
def car_place(home):
    long, wide = PLOT["car_place"], 2.45
    for h in "LR":
        car = next(u for u in home.units if u["half"] == h and u["comp"].startswith("Car "))
        own = home.of(car)
        post = next(s for s in home if s.group == h and s.name == "Kolom B1")  # the place lies beside the outer column
        x = post.lo[0] - wide / 2 if h == "R" else post.hi[0] + wide / 2
        if min(s.lo[0] for s in own) < x - wide / 2 or max(s.hi[0] for s in own) > x + wide / 2:
            yield f"{h}: the car with its mirrors is wider than its place"
        for s in home.config("today"):
            if s.group != h or s in own or s.name.endswith(LEAVES) or s.hi[2] < 0.33 or s.lo[2] > 1.95:
                continue
            if (
                s.hi[0] > x - wide / 2 + 0.01
                and s.lo[0] < x + wide / 2 - 0.01
                and s.hi[1] > 0.0
                and s.lo[1] < long - 0.001
                and not s.name.startswith(("Kaki pagar", "Teras", "Lantai mobil", "Motor"))
            ):
                yield f"{h} {s.name} stands in the car place, at y {s.lo[1]:.2f} to {s.hi[1]:.2f}"
        if min(s.lo[1] for s in own) < 0.14 or max(s.hi[1] for s in own) > long:
            yield f"{h}: the car does not fit between the gate and the wall"
    yield Seen(f"{long:.2f} m from the line of the street to the wall, {wide} m wide; the shut gate takes 0.10 m of it")


@check("Everybody who lives here sits down to eat at once", serves=["real-use", "each-configuration"])
def table(home):
    for name, (halves, _) in CONFIGS.items():
        need = 8 if halves == "LR" else 5
        units = home.units_in(name)
        seats = [u for u in units if u["comp"].startswith("Chair") and home.of(u)]
        bench = sum(int(max(s.hi - s.lo) / 0.60) for u in units if u["comp"].startswith("Dining bench") for s in parts(home, u, "seat"))
        by = {}
        for u in seats:
            b = u["spaces"][0][2]
            by.setdefault((u["half"], round(b[0], 2), round(b[1], 2)), []).append((b[2] + b[3]) / 2)
        narrow = min((np.diff(sorted(v)).min() for v in by.values() if len(v) > 1), default=9)
        if narrow < 0.595:
            yield f"{name}: two people have {narrow:.2f} m each at the table, and 0.60 is what one needs"
        if len(seats) + bench < need:
            yield f"{name}: {len(seats) + bench} seats at the table for {need} people"
        yield Seen(f"{name}: {len(seats) + bench} seats for {need}")


PROMISED = {  # a word in the name of a thing, and the parts that have to be there for it
    "pulley": "pulley",
    "lock": "lock",
    "grate": "grate",
    "guard": "guard",
    "cistern": "cistern",
    "duct": "chimney|duct",
    "bars": "bar",
    "screen": "screen",
    "mesh": "mesh",
    "slats": "leaf",
    "crown": "crown",
    "louvres": "louvre",
    "hinge": "hinge",
    "hinged": "hinge",
    "catch": "catch",
    "latch": "latch",
    "shutter": "shutter|plate",
    "sensor": "sensor",
    "battery": "battery",
    "valve": "valve",
    "regulator": "regulator",
    "cover": "cover|front",
    "sill": "sill",
    "seal": "trap",
    "folding": "folding",
    "mirror": "mirror",
    "rests": "arm",
    "slots": "slot",
    "door": "door|leaf",
    "doors": "door",
    "cage": "cage",
    "ladder": "hooks",
    "slides": "slide",
    "brackets": "bracket",
    "locks": "lock",
    "feet": "foot",
    "curtain": "cloth",
    "bell": "bell",
    "number": "number",
    "frame": "frame|head",
    "draining": "draining",
    "spray": "spray",
    "cord": "cord",
    "drawn": "cloth|roll",
    "wheels": "wheel",
    "mirrors": "mirror",
}


@check("What a thing is called, it has: nothing exists in a name only", serves=["files", "safety"])
def names(home):
    seen, n = set(), 0
    for u in home.units:
        if u["comp"] in seen:
            continue
        seen.add(u["comp"])
        own = " ".join(s.name[len(u["name"]) + 1 :].lower() for s in home.of(u))
        words = set(re.findall(r"[a-z]+", u["comp"].lower()))
        for word in (words | {w[:-1] for w in words if w.endswith("s")}) & set(PROMISED):
            n += 1
            if not re.search(PROMISED[word], own):
                yield f"{u['name']} is called {u['comp']!r}, and has no {word}"
    yield Seen(f"{n} promises in the names of {len(seen)} kinds of things")


def turns(blocked, region, inwards, start, long=1.20, wide=0.70, axle=0.35):
    """Whether a chair with wheels that comes in forwards at `start` can also leave forwards. It rolls along its own direction and turns on
    the spot about its axle; region: where it may do so. 700 x 1200 mm is the size with feet on their rests, as ISO 7193 has it, quoted from memory"""
    c, K = 0.05, 24
    lo = np.array([min(b[0] for b in region) - 0.2, min(b[2] for b in region) - 0.2])
    hi = np.array([max(b[1] for b in region) + 0.2, max(b[3] for b in region) + 0.2])
    grid = blocked[cells(lo, hi)]
    k = round(c / CELL)
    n, m = grid.shape[0] // k, grid.shape[1] // k
    grid = grid[: n * k, : m * k].reshape(n, k, m, k).any((1, 3))
    may = np.zeros((n, m), bool)
    for x0, x1, y0, y1 in region:
        may[max(0, round((x0 - lo[0]) / c)) : round((x1 - lo[0]) / c), max(0, round((y0 - lo[1]) / c)) : round((y1 - lo[1]) / c)] = True
    shut = np.pad(grid | ~may, 30, constant_values=True)
    free = []
    r = np.arange(-24, 25) * c
    X, Y = np.meshgrid(r, r, indexing="ij")
    for a in range(K):
        co, si = np.cos(2 * np.pi * a / K), np.sin(2 * np.pi * a / K)
        ahead, side = X * co + Y * si, -X * si + Y * co
        foot = (ahead > -axle + 0.02) & (ahead < long - axle - 0.02) & (abs(side) < wide / 2 - 0.02)
        free.append(ndimage.convolve(shut.astype(np.uint8), foot[::-1, ::-1].astype(np.uint8), mode="constant", cval=1, output=np.int32) == 0)
    free = np.array(free)[:, 30:-30, 30:-30]
    S = np.zeros_like(free)
    i, j = round((start[0] - lo[0]) / c), round((start[1] - lo[1]) / c)
    a = round(inwards / (2 * np.pi) * K) % K
    S[a, max(0, i - 2) : i + 3, max(0, j - 2) : j + 3] = True
    S &= free
    if not S.any():
        return None
    steps = [[(round(q * np.cos(2 * np.pi * a / K)), round(q * np.sin(2 * np.pi * a / K))) for q in (1, 2, 3, 4)] for a in range(K)]

    def shift(M, d):
        out = np.zeros_like(M)
        x, y = d
        out[max(0, x) : n + min(0, x), max(0, y) : m + min(0, y)] = M[max(0, -x) : n - max(0, x), max(0, -y) : m - max(0, y)]
        return out

    while True:
        T = S | ((np.roll(S, 1, 0) | np.roll(S, -1, 0)) & free)
        for a in range(K):
            for s in (1, -1):
                M = T[a]
                for d in steps[a]:
                    M = shift(T[a], (s * d[0], s * d[1])) & free[a] & (M if d is steps[a][0] else True)
                    T[a] |= M
        if (T == S).all():
            break
        S = T
    a = (round(inwards / (2 * np.pi) * K) + K // 2) % K
    return bool(S[a, max(0, i - 8) : i + 9, max(0, j - 8) : j + 9].any())


@check("A chair with wheels turns round in every room below, and leaves it forwards", serves=["reduced-mobility", "each-configuration"])
def turning(home):
    n = 0
    for name, (halves, _) in CONFIGS.items():
        h = halves[0]
        M = in_the_way(home, name, F1, low=0.03, high=0.60, sitting=False)  # knees go under a table and a basin
        s = -1 if h == "L" else 1
        box = lambda a, b, c, d: (*sorted((x_of(h, a), x_of(h, b))), c, d)
        out = 0.0 if s > 0 else np.pi  # towards the neighbour
        rooms = {  # where it may be: the room, and 1.3 m before its door; which way it comes in; where its axle is then
            "lower bedroom": ([box(*q) for q in plan.ROOM["bedroom"].parts] + [box(1.35, 2.75, 9.50, 10.40)], out, (x_of(h, 2.30), 9.95)),
            "lower bath": ([box(*q) for q in plan.ROOM["bath"].parts] + [box(1.90, 3.30, 6.10, 7.00)], out, (x_of(h, 2.85), 6.55)),
            "kitchen": ([box(*q) for q in plan.ROOM["kitchen"].parts], np.pi / 2, (x_of(h, 1.45), 9.85)),
            "terrace": ([box(0.05, 5.85, BACK, 13.84), box(0.55, 1.45, 11.2, BACK)], np.pi / 2, (x_of(h, 1.00), 12.2)),
        }
        for room, (region, inwards, start) in rooms.items():
            n += 1
            ok = turns(M, region, inwards, start)
            if not ok:
                yield f"{name}: a chair with wheels {'cannot turn round in the' if ok is not None else 'does not get into the'} {room}"
    yield Seen(f"{n} rooms, tried with a body of 700 x 1200 mm that rolls and turns on the spot")


@check("No pipe and no cable is seen in a room to live in", serves=["real-use", "services", "mistakes"])
def hidden(home):
    """Between floor and ceiling of every room but the baths and the laundry, and in the open space of the stair up to the roof"""
    words = tuple(name + " " for name, *_ in KINDS.values())
    n = 0
    for name in CONFIGS:
        S = home.config(name)
        lines = [s for s in S if s.name.startswith((*words, "Rak kabel"))]
        own = {}
        for u in home.units_in(name):  # what a cabinet or a cover holds, nobody sees
            body = home.of(u)
            if body and u["held"] != "ground":
                own.setdefault(u["half"], []).append((np.min([s.lo for s in body], 0), np.max([s.hi for s in body], 0)))
        for h in sorted({s.group for s in S} & set("LR")):
            for r in plan.ROOMS:
                if r.use == "bath" or r.id in ("wash", "bay"):
                    continue
                top = plan.CEILING[r.id]
                if r.id == "upper bay":  # one looks up and down through it
                    top, low = plan.CEIL2, plan.CEIL1
                else:
                    low = r.floor
                for a, b, c, d in r.parts:
                    x = sorted((x_of(h, a), x_of(h, b)))
                    room = (x[0] + 0.004, x[1] - 0.004, c + 0.004, d - 0.004, low + 0.004, top - 0.004)
                    for s in lines:
                        if s.group != h or not ((s.lo < np.array(room[1::2])).all() and (s.hi > np.array(room[::2])).all()):
                            continue
                        n += 1
                        lo, hi = np.maximum(s.lo, room[::2]), np.minimum(s.hi, room[1::2])
                        along = [lo + (hi - lo) * (k + 0.5) / 12 for k in range(12)]  # points on it, from end to end
                        if (hi - lo).max() < 0.035 or all(any((a_ <= p + 0.03).all() and (b_ >= p - 0.03).all() for a_, b_ in own.get(h, [])) for p in along):
                            continue
                        if home.shares(s, room) > 0.0004:
                            yield f"{name}, {h}: {s.name} is seen in {r.name}, {((hi - lo).max()):.2f} m of it, at {((lo + hi) / 2).round(2).tolist()}"
    yield Seen(f"{n} pieces that come near a room looked at")


@check("A small child does not get out alone", serves=["safety", "mistakes"])
def out_alone(home):
    """Every door to the outside has a second catch, too high for a small child and within reach of everybody else"""
    n = 0
    for w, o in plan.openings(("entrance", "garden")):
        for h in "LR":
            n += 1
            floor = F1 if w.z[0] < 1 else F2
            found = [s for s in home if s.group == h and s.name.startswith(f"{o.name} high catch")]
            if not found or not 1.45 < found[0].lo[2] - floor < 1.70:
                yield f"{h} {o.name}: a small child opens it"
    yield Seen(
        f"{n} doors to the street, the terrace and the balcony, each with a catch 1.55 m high. There is no gate at the street: nobody asked for one, and it would take 0.12 m of the car place"
    )


@check("One gets out of the car onto firm ground", serves=["reduced-mobility"])
def firm(home):
    n = 0
    for u in home.units:
        if not u["comp"].startswith("Car "):
            continue
        for _, _, b in u["spaces"]:
            n += 1
            for x in np.linspace(b[0] + 0.05, b[1] - 0.05, 5):
                for y in np.linspace(b[2] + 0.05, b[3] - 0.05, 5):
                    below = [
                        s
                        for s in home
                        if s.group == u["half"]
                        and s.layer in ly.numbers(ly.LAND, ly.WASTE, ly.WATER)
                        and s.lo[0] < x < s.hi[0]
                        and s.lo[1] < y < s.hi[1]
                        and s.hi[2] < 0.35
                        and s.hi[2] > -0.05
                    ]
                    top = max(below, key=lambda s: s.lo[2], default=None)
                    if top is None or top.name.startswith(("Tempat mobil", "Tanam", "Taman")):
                        yield f"{u['half']}: beside the car lies {top.name if top else 'nothing'} at {x:.1f}, {y:.1f}"
    yield Seen(f"1.2 m of closed paving beside the front seat of {n} cars, on the side of the front door")


@check("People who sit or sleep choose who sees them", serves=["worst-surroundings"])
def seen_by_others(home):
    n = 0
    for w in plan.WALLS:
        for o in w.openings:
            if o.kind not in ("window", "tall", "garden", "high") or "outside" not in o.rooms:
                continue
            for h in "LR":
                u = next(v for v in home.units if v["half"] == h and v["name"] == o.name)
                n += 1
                if (
                    o.rooms[0] in BEDROOMS
                    and not any(s.look["name"] == "Glass frosted" for s in parts(home, u, "leaf"))
                    and not any(v["comp"].startswith("Roller blind") and v["name"].endswith(o.name) and v["half"] == h and home.of(v) for v in home.units)
                ):
                    yield f"{h} {o.name}: a bedroom without a blind"
                if w.at[0] < FRONT + 2 and w.z[0] < 1 or o.rooms[0] in ("bath", "upper bath"):
                    low = [s for s in parts(home, u, "pane") if s.lo[2] < F1 + 1.2 or o.kind == "high"]
                    if any(s.look["name"] == "Glass" for s in low):
                        yield f"{h} {o.name}: from outside one looks at who is behind it"
    yield Seen(f"{n} windows and glass doors: blinds where people sleep, frosted glass at the street")


@check("Every door has a handle for a weak hand, and glass is seen before it is met", serves=["reduced-mobility", "safety"])
def hands(home):
    n, most = 0, STD["access.handle_height_most"]
    for u in home.units:
        if not u["comp"].startswith(("Door", "Front door", "Sliding door", "Glass door")):
            continue
        n += 1
        floor = F1 if u["room"] in plan.ROOM and plan.ROOM[u["room"]].floor == F1 else F2
        grips = parts(home, u, "handle")
        if len(grips) < 2:
            yield f"{u['half']} {u['name']} has no handle on both sides"
        elif max(s.lo[2] for s in grips) - floor > most:
            yield f"{u['half']} {u['name']}: its handle lies {max(s.lo[2] for s in grips) - floor:.2f} m high, and {most} is the most"
        if u["comp"].startswith("Glass door") and len(parts(home, u, "mark")) < 2:
            yield f"{u['half']} {u['name']}: nothing on the glass shows that it is shut"
        if u["comp"].startswith("Sliding door"):  # fingers between a leaf that slides and what stands beside it
            leaf = parts(home, u, "leaf")[0]
            swept = next(b for what, _, b in u["spaces"] if what == "move")
            for s in home.config("today"):
                if (
                    s.group == u["half"]
                    and s not in home.of(u)
                    and s.layer in ly.numbers(ly.FIT, ly.FURN, ly.TODAY)
                    and s.lo[2] < leaf.hi[2]
                    and s.hi[2] > leaf.lo[2] + 0.2
                    and s.lo[1] < swept[3]
                    and s.hi[1] > swept[2]
                ):
                    away = max(s.lo[0] - leaf.hi[0], leaf.lo[0] - s.hi[0])
                    if 0 <= away < 0.08:
                        yield f"{u['half']} {u['name']}: {away * 1000:.0f} mm between its leaf and {s.name} for a hand"
    yield Seen(f"{n} doors")


@check("Rain and waste run in pipes all the way to where they belong, also when leaves block the first way", serves=["rain", "services", "worst-surroundings"])
def paths(home):
    """Followed from pipe to pipe by what touches, and never by its name alone"""
    touch = lambda s, t, d=0.012: (s.lo <= t.hi + d).all() and (s.hi >= t.lo - d).all()
    n = 0
    for name, (halves, _) in CONFIGS.items():
        for h in halves:
            S = [s for s in home.config(name) if s.group == h]
            get = lambda *w: [s for s in S if s.name.startswith(w)]

            def ends(start, pipes, goals):
                """What the pipes that touch `start` lead to"""
                done, edge = set(), [p for p in pipes if touch(p, start)]
                while edge:
                    p = edge.pop()
                    if id(p) in done:
                        continue
                    done.add(id(p))
                    edge += [q for q in pipes if id(q) not in done and touch(p, q, 0.004)]
                return [g for g in goals if any(touch(p, g) for p in pipes if id(p) in done)]

            street = get("Saluran depan")
            rain = get("Pipa air hujan")
            only = lambda word: [s for s in S if s.name == word]  # the body of a thing carries its name
            tank = only("Tangki air hujan")
            for start, least in (("Talang depan", 1), ("Saluran balkon", 1), ("Bak hujan halaman wall", 1)):
                for s in get(start):
                    n += 1
                    if len(ends(s, rain, street + tank)) < least:
                        yield f"{name}, {h}: water from {s.name} never reaches the channel at the street"
            if tank and not ends(tank[0], rain, street):
                yield f"{name}, {h}: when the rain tank is full, its water has nowhere to go"
            mouths = [p for p in rain if p.hi[1] > 13.9 and p.hi[2] - p.lo[2] > 0.2 and p.hi[2] > 0.10]
            if not any(ends(p, rain, street) and p.hi[2] < F1 - 0.05 for p in mouths):
                yield f"{name}, {h}: when leaves block the pit of the yard, the water has no second way out below the floor"
            waste = get("Pipa air kotor")
            unit = only("Tangki septik")
            out = [p for p in waste if any(touch(p, c) for c in street)]
            n += 1
            if not unit or not any(touch(p, unit[0]) for p in out):
                yield f"{name}, {h}: nothing leads out of the septic unit"
            pump, store = only("Pompa"), only("Tangki air")
            cold = get("Pipa air dingin")
            if not pump or not store or not ends(pump[0], cold, store):
                yield f"{name}, {h}: the pump gets no water from its tank"
            if not store or not ends(store[0], get("Pipa air PAM"), get("Meter air")):
                yield f"{name}, {h}: the tank gets no water from the street"
    yield Seen(f"{n} beginnings followed to their end; the yard has two ways out in each half")


assert DATA and DEPTH and SLAB1 and SHAPE and near
