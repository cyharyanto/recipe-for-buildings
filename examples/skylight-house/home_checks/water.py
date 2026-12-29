"""Water: pipes and floors fall, rain leaves, and a blocked drain does not reach the floor inside."""

import climate
import numpy as np
from checking import Seen, check
from levels import BACK, F1, F2, FRONT
from project import PLOT

from .view import CONFIGS

FALL = 0.0095  # 1:100 for waste pipes of 50 mm and more; from plumbing handbooks, the Indonesian standard was not read


def axis(s):
    """The two ends of a straight pipe"""
    v = np.asarray(s.mesh.vertices)
    mid = v.mean(0)
    _, _, w = np.linalg.svd(v - mid, full_matrices=False)
    t = (v - mid) @ w[0]
    return v[t < t.min() + 1e-3].mean(0), v[t > t.max() - 1e-3].mean(0)


@check("Waste and rain pipes that lie down have a fall", serves=["services", "rain"])
def pipes_fall(home):
    n, least = 0, 9.0
    for s in home:
        if s.name.startswith(("Pipa air kotor", "Pipa air hujan", "Pipa buangan AC")):
            a, b = axis(s)
            flat = np.hypot(*(b - a)[:2])
            if flat < 0.30 or abs(b[2] - a[2]) > flat:
                continue
            n += 1
            fall = abs(b[2] - a[2]) / flat
            need = 0.009 if "hujan" in s.name or "AC" in s.name else FALL
            least = min(least, fall)
            if fall < need:
                yield f"{s.group} {s.name} falls 1:{1 / max(fall, 1e-6):.0f} over {flat:.2f} m at y {a[1]:.1f}"
    yield Seen(f"{n} lying pipes, the flattest falls 1:{1 / max(least, 1e-6):.0f}")


@check("Waste runs downhill all the way to the septic unit", serves=["services", "rain"])
def downhill(home):
    """From the septic unit back up through every joint: the far end of each pipe lies higher than the near one"""
    n = 0
    touch = lambda lo, hi, a, b, d=0.02: (lo <= b + d).all() and (hi >= a - d).all()
    for h in "LR":
        street = [s for s in home if s.group == h and s.name.startswith("Saluran depan")]
        rods = [(s, *axis(s)) for s in home if s.group == h and s.name.startswith("Pipa air kotor") and not any(touch(s.lo, s.hi, c.lo, c.hi) for c in street)]
        pits = [(s.lo, s.hi) for s in home if s.group == h and s.name.startswith("Bak kontrol")]
        unit = [(s.lo, s.hi) for s in home if s.group == h and s.name == "Tangki septik"]
        done, edge = set(), [(i, a, b) for a, b in unit for i, (s, _, _) in enumerate(rods) if touch(s.lo, s.hi, a, b)]
        while edge:
            i, a0, b0 = edge.pop(0)
            if i in done:
                continue
            done.add(i)
            s, p, q = rods[i]
            away = lambda v: np.linalg.norm(np.maximum(0, np.maximum(a0 - v, v - b0)))
            near_, far = (p, q) if away(p) <= away(q) else (q, p)
            flat = np.hypot(*(far - near_)[:2])
            n += 1
            if flat > 0.25 and far[2] < near_[2] + 0.005 * flat:
                yield f"{h} {s.name} runs uphill: {near_[2]:.3f} m at its lower joint, {far[2]:.3f} at the other"
            edge += [(j, s.lo, s.hi) for j, (t, _, _) in enumerate(rods) if j not in done and touch(t.lo, t.hi, s.lo, s.hi, 0.004)]
            edge += [(j, a, b) for a, b in pits if touch(s.lo, s.hi, a, b) for j, (t, _, _) in enumerate(rods) if j not in done and touch(t.lo, t.hi, a, b)]
        lost = [r[0].name for i, r in enumerate(rods) if i not in done]
        if lost:
            yield f"{h}: {len(lost)} waste pipes never reach the septic unit, such as {lost[0]}"
    yield Seen(f"{n} pipes followed from the septic unit upwards")


@check("The floor of each bath falls to its drain", serves=["rain", "safety"])
def floors_fall(home):
    n = 0
    for u in home.units:
        if not u["comp"].startswith("Floor drain"):
            continue
        grate = next(s for s in home.of(u) if s.name.endswith("grate"))
        word = {"bath": "Lantai bawah KM", "upper bath": "Lantai atas KM", "wash": "Lantai cuci"}[u["room"]]
        floors = [s for s in home if s.group == u["half"] and s.name.startswith(word)]
        if not floors:
            yield f"{u['half']} {u['name']}: no floor around it"
            continue
        for s in floors:
            v = np.asarray(s.mesh.vertices)
            top = np.array([q for q in v if q[2] >= max(p[2] for p in v if abs(p[:2] - q[:2]).max() < 1e-4) - 1e-6 and q[2] > s.lo[2] + 0.005])
            n += 1
            if "jalur" in s.name:
                if s.hi[2] < grate.hi[2] - 1e-4:
                    yield f"{u['half']} {s.name} lies below the drain"
                continue
            i = 1 if word == "Lantai cuci" else 0  # along which axis it falls
            mid = (grate.lo[i] + grate.hi[i]) / 2
            far, near_ = top[np.argmax(abs(top[:, i] - mid))], top[np.argmin(abs(top[:, i] - mid))]
            fall = (far[2] - near_[2]) / abs(far[i] - near_[i])
            if fall < 0.0098:
                yield f"{u['half']} {s.name} falls 1:{1 / max(fall, 1e-6):.0f} to its drain, and 1:100 is the least"
            if near_[2] < grate.hi[2] - 1e-4:
                yield f"{u['half']} {s.name} ends below the grate"
    yield Seen(f"{n} pieces of floor around the drains")


@check("Rain leaves: gutters, pipes and the yard carry the worst five minutes", serves=["rain", "worst-surroundings"])
def rain(home):
    r = climate.rain()
    if min(r["gutter"], r["pipes"]) < r["roof"]:
        yield f"the roof sheds {r['roof']:.1f} l/s; the gutter carries {r['gutter']:.1f} and its pipes {r['pipes']:.1f}"
    if r["under"] < r["yard"]:
        yield f"the yard gets {r['yard']:.1f} l/s, and the pipe under the house carries {r['under']:.1f}"
    if r["second"] < r["yard"]:
        yield f"when leaves block the pit, {r['yard']:.1f} l/s look for the second way, and it carries {r['second']:.1f}"
    if r["spill"] < r["roof"]:
        yield "a blocked gutter fills faster than it spills over its front edge"
    gutter = [s for s in home if s.name.startswith("Talang depan")]
    if len(gutter) != 2 or any(s.hi[1] > FRONT for s in gutter):
        yield "the gutter does not hang in front of the house, where it may spill"
    yield Seen(
        f"{PLOT['design_rain']:.0f} mm/h: roof {r['roof']:.1f} l/s for a gutter of {r['gutter']:.1f}; yard {r['yard']:.1f} for a pipe of {r['under']:.1f}; when leaves block the pit, a second inlet carries {r['second']:.1f}; if both are blocked, {r['minutes_blocked']:.0f} minutes until the terrace gets wet"
    )


@check("Water outside stays lower than the floor inside", serves=["rain", "mistakes"])
def levels(home):
    top = lambda word: [float(s.hi[2]) for s in home if s.name.startswith(word)]
    garden, terrace, porch = max(top("Taman belakang")), max(top("Teras belakang")), max(top("Teras depan"))
    if F1 - garden < 0.14:
        yield f"the garden lies {(F1 - garden) * 1000:.0f} mm below the floor"
    if not porch <= F1 - 0.015 or not terrace <= F1 - 0.015:
        yield "porch or terrace lie as high as the floor inside"
    street = min(s.lo[2] for s in home if s.name.startswith("Saluran depan"))
    if street < PLOT["street_drain"]:
        yield "the channel at the street lies below the drain that it runs into"
    yield Seen(
        f"floor {F1 * 1000:.0f} mm above the street, garden {(F1 - garden) * 1000:.0f} mm below the floor, terrace and porch {(F1 - terrace) * 1000:.0f}"
    )


@check("Every room with water can be shut off, and every drain keeps a water seal", serves=["maintenance", "mistakes"])
def valves(home):
    for name, (halves, _) in CONFIGS.items():
        for h in halves:
            S = [s for s in home.config(name) if s.group == h]
            for want in ("utama", "dapur", "KM bawah", "KM atas", "mesin cuci"):
                here = [s for s in S if s.name == f"Keran henti {want}"]
                if not here:
                    yield f"{name}, {h}: no valve {want}"
                elif not any((here[0].lo <= p.hi + 0.005).all() and (here[0].hi >= p.lo - 0.005).all() for p in S if p.name.startswith("Pipa air dingin")):
                    yield f"{name}, {h}: valve {want} sits on no pipe"
            for u in home.units_in(name):
                if u["half"] == h and any(k == "waste" for k, _ in u["ports"]) and not u["comp"].startswith("Washing"):
                    if not any("trap" in s.name for s in home.of(u)):
                        yield f"{name}: {h} {u['name']} has no water seal"
    yield Seen(
        "five valves in each half; seals looked for at every sink, basin and floor drain. The washing machine drains into a stand pipe, whose seal is not drawn"
    )


assert BACK and F2
