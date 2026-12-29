"""Light, air and heat of the rooms with everything around built up, room for possessions, and sizes that can be bought."""

import re

import climate
import numpy as np
import plan
from checking import Seen, check
from project import DATA, STD
from sizes import Size, explained, unexplained

from .view import CONFIGS, LEAVES


def open_sky(home, x, y, z, behind=8.0, n=1500):
    """Share of an even sky, in percent, that a level surface at this point sees between all solids of the model that are not glass. Neighbours stand
    8 m high on both sides, behind, and across the street. Blinds are up and leaves are out of the way"""
    if not hasattr(home, "_shade"):
        own = [
            s.mesh.triangles
            for s in home.config("today")
            if s.look["pbrMetallicRoughness"]["baseColorFactor"][3] > 0.9 and not s.name.startswith("Tirai") and not s.name.endswith(LEAVES)
        ]
        home._shade = np.concatenate(own).astype(np.float32)
    box = lambda x0, x1, y0, y1, h: np.array(
        [
            [(x0, y0, 0), (x1, y0, 0), (x1, y0, h)],
            [(x0, y0, 0), (x1, y0, h), (x0, y0, h)],
            [(x0, y1, 0), (x1, y1, 0), (x1, y1, h)],
            [(x0, y1, 0), (x1, y1, h), (x0, y1, h)],
            [(x0, y0, 0), (x0, y1, 0), (x0, y1, h)],
            [(x0, y0, 0), (x0, y1, h), (x0, y0, h)],
            [(x1, y0, 0), (x1, y1, 0), (x1, y1, h)],
            [(x1, y0, 0), (x1, y1, h), (x1, y0, h)],
        ],
        np.float32,
    )
    T = np.concatenate([box(-6, -0.005, 2.5, 15, 8), box(12.005, 18, 2.5, 15, 8), box(-6, 18, 15.005, 21, behind), box(-6, 18, -14.5, -8.5, 8), home._shade])
    p = np.array([x, y, z], np.float32)
    T = T[T[:, :, 2].max(1) > z]
    big = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / np.linalg.norm(T.mean(1) - p, axis=1) ** 2
    T = T[np.argsort(-big)]
    k = np.arange(n) + 0.5  # evenly over the sky, and the same in every run
    r, a = np.sqrt(k / n), k * np.pi * (3 - np.sqrt(5))
    rays = np.c_[r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)].astype(np.float32)
    for i in range(0, len(T), 300):
        if not len(rays):
            break
        A, e, f = T[i : i + 300, 0], T[i : i + 300, 1] - T[i : i + 300, 0], T[i : i + 300, 2] - T[i : i + 300, 0]
        Q = np.cross(p - A, e)
        P = np.cross(rays[:, None], f[None])
        with np.errstate(divide="ignore", invalid="ignore"):
            det = (P * e[None]).sum(2)
            u, v, w = (P * (p - A)[None]).sum(2) / det, (rays @ Q.T) / det, (f * Q).sum(1)[None] / det
            rays = rays[~((abs(det) > 1e-9) & (u >= 0) & (v >= 0) & (u + v <= 1) & (w > 1e-4)).any(1)]
    return 100 * len(rays) / n


TOLD = " ".join(f["what"] for f in DATA["falls_short"])


@check("Rooms get light from the sky, also when everything around is built up, or the owner is told", serves=["worst-surroundings", "sustainable"])
def daylight(home):
    worst, one = climate.daylight(), climate.daylight(behind=4.0)
    short, seen = [], []
    for r, depth, where, _, _, lim in worst:  # looked at in the solids themselves, because a calculation forgets what somebody added
        if where != "middle":
            continue
        u = (min(p[0] for p in r.parts) + max(p[1] for p in r.parts)) / 2
        street = r.id in ("front", "upper front")
        y = (min(p[2] for p in r.parts) + max(depth / 3, 0.75)) if street else (max(p[3] for p in r.parts) - max(depth / 3, 0.75))
        z = r.floor + 0.75
        real = open_sky(home, 6.0 - u, y, z)
        seen.append(f"{r.name} {real:.2f}")
        told = {"Dapur & makan": "kitchen", "Kamar bawah": "lower bedroom"}.get(r.name, "?") in TOLD
        if real < lim and not told:
            yield f"{r.name}: {real:.2f} % of the sky between the solids, {lim:.2f} is the least, and nobody was told"
        if real < lim and told and open_sky(home, 6.0 - u, y, z, behind=4.0) < lim:
            yield f"{r.name}: too little sky even with one storey behind, and the owner is told otherwise"
    for (r, _, where, sf, all_, lim), (*_, sf1, _, _) in zip(worst, one):
        if sf >= lim:
            continue
        if sf1 < lim:
            yield f"{r.name}, {where}: {sf1:.2f} % of the sky even with one storey behind, and {lim:.2f} is the least"
        elif {"Dapur & makan": "kitchen", "Kamar bawah": "lower bedroom"}.get(r.name, "?") not in TOLD:
            yield f"{r.name}, {where}: {sf:.2f} % of the sky, {lim:.2f} is the least, and nobody was told"
        else:
            short.append(f"{r.name} {where} {sf:.2f} of {lim:.2f} ({all_:.1f} with reflections; {sf1:.2f} with one storey behind)")
    family = open_sky(home, 6.0 + 3.9, 8.25, plan.ROOM["bay"].floor + 0.75)
    if family < 0.35 * 3.5:
        yield f"the family room on the right gets {family:.2f} % of the sky through the roof, and {0.35 * 3.5:.2f} is the least for a room as deep"
    seen.append(f"Ruang keluarga {family:.2f}")
    yield Seen(
        f"between the solids: {', '.join(seen)}; {len(worst)} points calculated; with 8 m walls on every side these FALL SHORT and the owner is told: {'; '.join(short) or 'none'}"
    )


@check("Every room can be aired through openings that may stay open", serves=["worst-surroundings", "sustainable"])
def air(home):
    fans = {u["room"] for u in home.units if u["comp"].startswith("Exhaust")}
    n = 0
    for r, out, doors, within in climate.air():
        if r.id in ("middle",):
            continue  # one space with the rooms in front and behind
        n += 1
        if out / r.area < climate.AIR_LEAST and r.id not in fans:
            yield f"{r.name}: windows open {out / r.area:.1%} of the floor, and {climate.AIR_LEAST:.0%} is the least"
    q, times = climate.draught()
    if times < 1:
        yield f"without wind the air changes only {times:.1f} times an hour"
    yield Seen(f"{n} rooms; without any wind the stair pulls {q:.0f} m3/h, {times:.1f} changes an hour")


@check("Walls and roof keep the heat out", serves=["sustainable", "weather"])
def heat(home):
    o, r, wwr, _ = climate.envelope()
    if o > climate.ENVELOPE_MOST or r > climate.ENVELOPE_MOST:
        yield f"walls {o:.0f} and roof {r:.0f} W/m2, where {climate.ENVELOPE_MOST:.0f} is the most"
    if wwr >= climate.WWR_MOST:
        yield f"{wwr:.0%} of the outer walls is glass"
    wool = [s for s in home if s.name.startswith("Insulasi") and s.hi[2] - s.lo[2] > 0.099]
    for h in "LR":
        if not any(s.group == h for s in wool):
            yield f"the insulation above the ceiling of {h} is missing in the model"
    a, b = climate.under_the_roof()
    yield Seen(
        f"walls {o:.0f}, roof {r:.0f} of {climate.ENVELOPE_MOST:.0f} W/m2 by a simplified count; ceiling {a:.1f} C at the hottest hour, {b:.1f} without insulation"
    )


@check("Everything a household owns has a place", serves=["storage", "each-configuration"])
def storage(home):
    places = {  # what, and the units where it goes
        "shoes": ("Bangku sepatu",),
        "garden tools and a spare gas cylinder": ("Lemari kebun",),
        "bins": ("Tempat sampah",),
        "a motorcycle": ("Motor",),
        "a folded wheelchair and a pushchair": ("Lemari kursi roda", "Gudang bawah tangga"),
        "brooms, ladder and suitcases": ("Gudang bawah tangga",),
        "rice and dry food": ("Lemari pangan", "Kabinet gantung 1", "Kabinet dapur 1"),
        "linen": ("Lemari linen",),
        "gas": ("Kotak gas",),
        "clothes upstairs, front": ("Lemari depan",),
        "clothes upstairs, back": ("Lemari belakang",),
        "clothes downstairs": ("Lemari bawah tangga 1", "Lemari kamar tamu"),
        "washing powder": ("Rak di atas mesin cuci",),
    }
    for name, (halves, _) in CONFIGS.items():
        units = home.units_in(name)
        for what, where in places.items():
            for h in halves if what.startswith("clothes") else halves[:1]:
                if not any(u["name"] in where and u["half"] == h for u in units):
                    yield f"{name}, {h}: no place for {what}"
        yield Seen(f"{name}: {sum(u['stores'] for u in units):.1f} m3 in {sum(u['stores'] > 0 for u in units)} cupboards and shelves")


@check("Doors and windows have standard sizes, or say why not", serves=["can-be-bought"])
def standard_sizes(home):
    sizes = []
    for w in plan.WALLS:
        for o in w.openings:
            if o.kind in ("gap", "wardrobe", "vent", "duct"):
                continue
            door = o.kind in ("entrance", "hinged", "sliding", "garden")
            sizes.append(Size(o.name, "width of the opening", round(o.b - o.a, 3), tuple(STD["door.opening_widths" if door else "window.opening_sizes"])))
            sizes.append(Size(o.name, "height of the opening", round(o.z1 - o.z0, 3), tuple(STD["door.opening_heights" if door else "window.opening_sizes"])))
    yield from unexplained(sizes)
    yield Seen(f"{len(sizes) // 2} openings of a half" + "".join(f"; {line}" for line in explained(sizes)))


PRODUCT = re.compile(r"(\d\.\d+) x (\d\.\d+)(?: x (\d\.\d+))? m\b")
HEAVY = 100  # watts: from here on something is a machine with a size of its own, and not a lamp or a plug


@check("Beds, vehicles and machines are drawn no smaller than one that is sold, and what nobody looked up says so", serves=["real-sizes"])
def real_products(home):
    """What is drawn too small does not fit later. The body in the file is measured, and not what its name says"""
    held, common, asked = [], [], set()
    for u in home.units:
        if u["comp"] in asked or not u["size"]:
            continue
        asked.add(u["comp"])
        said, own = PRODUCT.search(u["source"]), home.of(u)
        must = u["comp"].startswith(("Bed", "Car ", "Motorcycle", "Fridge")) or (u["watts"] >= HEAVY and not u["comp"].startswith("Socket"))
        if not said:
            if must and "common" not in u["source"]:
                yield f"{u['name']}: no product and no word that its size is only a common one"
            if "common" in u["source"]:
                common.append((must, u["name"]))
            continue
        w, d, high = (float(v) if v else 0.0 for v in said.groups())
        body = np.max([s.hi for s in own], 0) - np.min([s.lo for s in own], 0)
        for what, there, sold in zip(("narrow side", "long side", "height"), (*sorted(body[:2]), body[2]), (*sorted((w, d)), high)):
            if there < sold - 0.002:
                yield f"{u['name']}: {there * 1000:.0f} mm at its {what}, and the one that is sold has {sold * 1000:.0f}"
        held.append(u["name"])
    yield Seen(
        f"{len(held)} kinds of things hold a product that was looked up: {', '.join(held)}. {len(common)} kinds have a common size that nobody looked up, and these of them are beds or machines: {', '.join(n for m, n in common if m) or 'none'}"
    )


@check("What has to come in fits through the door, and up the stair", serves=["real-use", "real-sizes"])
def moving_in(home):
    import furnish

    treads = [s for s in home if s.group == "L" and s.name == "Tangga tread 1"]
    up = treads[0].hi[1] - treads[0].lo[1] - 0.10  # between the hand rails
    front, high, garden = furnish.CLEAR["P1 with both leaves"], 2.03, furnish.CLEAR["P4"]
    seen, n = set(), 0
    for u in home.units:
        if (
            not u["size"]
            or u["source"].startswith(("built in", "cast", "opening", "cabinet"))
            or u["comp"].startswith(("Car", "Septic", "Sliding", "Concrete"))
            or u["comp"] in seen
        ):
            continue
        seen.add(u["comp"])
        n += 1
        a, b, _ = sorted(u["size"])
        if u["comp"].startswith("Bed "):
            a, b = 0.22, float(u["comp"].split()[1]) / 100  # its frame comes in parts, the mattress whole
        above = u["room"] in plan.ROOM and plan.ROOM[u["room"]].floor > 1
        way = min(front, up) if above else garden if u["room"] == "outside" and any(box[2] > 12 for *_, box in u["spaces"]) else front
        if a > way or b > high:
            yield f"{u['name']}, {a:.2f} x {b:.2f} m at its smallest, does not pass {way:.2f} x {high:.2f} m"
    yield Seen(
        f"{n} things; {front:.2f} m at the front door with both leaves open, {up:.2f} m between the rails of the stair, {garden:.2f} m to the garden. A long thing stands up on the landing, which is 2.5 m high"
    )
