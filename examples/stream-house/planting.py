"""What grows where: one plan of plants for the pictures, the sheet and the list for the nursery.

    planting.py MODEL.json [OUT.json]     where each plant stands, how many of each kind, and whether a child could climb one near the water
                                          or one hangs into the path, and whether the path has green beside it
    planting.py MODEL.json --planted      do these checks notice a tree beside the fence, or beside the path, and a path without green?

Every kind grows by itself around Cairns: it stands in the species lists of the native plants society there (SOURCES). The one
exception is the frangipani in the court, which the family sits under. Heights are what the garden allows after some years: a guess for the
nursery to confirm. A plant stands only where the model has soil, clear of paving, walls and water, and tall ones clear of eaves.
Near a fence to the water stand only plants that carry no child, because a fence that can be climbed beside a tree is no fence.
"""

import json
import math
import random
import sys

from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep

import plan as P

SOURCES = {
    "Cairns": "https://sgapcairns.org.au/SpeciesLists/Species%20list%20for%20Cairns%20Regional%20Council%20area.pdf",
    "Wonga Beach": "https://sgapcairns.org.au/SpeciesLists/Species%20list%20for%20Wonga%20Beach.pdf",
}
REACH = 0.90  # nothing to climb on this near the glass of the pool
# nothing poisonous grows where small children play: no crinum or Cardwell lily, though both are native
# key: botanic name, what people call it, height, width, does it carry a child, what it does here
KINDS = {
    "pandanus": (
        "Pandanus tectorius",
        "Beach pandan",
        3.4,
        2.2,
        True,
        "stands in the lawn by the pond, on stilts, with leaves that rustle; its edges are toothed, so it is away from every way",
    ),
    "palm": ("Archontophoenix alexandrae", "Alexandra palm", 6.5, 1.6, False, "a slender trunk and shade that moves"),
    "tree fern": ("Cyathea cooperi", "Scaly tree fern", 2.6, 2.4, False, "a roof of lace over the falls"),
    "fan palm": ("Licuala ramsayi", "Queensland fan palm", 2.0, 2.2, False, "round leaves with the light behind them, in the shade of the court"),
    "ginger": ("Alpinia caerulea", "Native ginger", 1.5, 1.0, False, "thick green to the neighbours; its fruit can be eaten"),
    "cordyline": ("Cordyline manners-suttoniae", "Native cordyline", 1.7, 0.7, False, "upright, for narrow places"),
    "nest fern": ("Asplenium australasicum", "Bird's nest fern", 0.8, 1.1, False, "between the stones, in the shade"),
    "weevil lily": ("Molineria capitulata", "Weevil lily", 0.8, 0.9, False, "pleated leaves that lean over the water"),
    "mat rush": ("Lomandra hystrix", "Creek mat rush", 0.8, 0.8, False, "holds the bank with its roots"),
    "flax lily": ("Dianella caerulea", "Flax lily", 0.5, 0.45, False, "low and tough, with blue berries"),
    "beach cabbage": ("Scaevola taccada", "Cardwell cabbage", 0.9, 1.0, False, "takes the salt wind first"),
    "morning glory": ("Ipomoea pes-caprae", "Goat's foot", 0.12, 0.8, False, "lies flat at the end of the garden, so that the sea is seen"),
    "violet": ("Viola hederacea", "Native violet", 0.08, 0.30, False, "covers the ground between the others"),
    "native gardenia": (
        "Atractocarpus fitzalanii",
        "Brown gardenia",
        3.0,
        1.2,
        True,
        "white flowers that smell in the evening; to be confirmed at the nursery",
    ),
    "frangipani": ("Plumeria obtusa", "Frangipani, not native", 3.6, 3.0, True, "the tree one sits under"),
    "water chestnut": (
        "Eleocharis dulcis",
        "Water chestnut",
        0.65,
        0.3,
        False,
        "stands on the shelf in the water and hides the small fish; its tubers can be eaten",
    ),
    "water lily": ("Nymphaea immutabilis", "Blue water lily", 0.1, 1.1, False, "its leaves shade the deep water, which stays cooler and clearer"),
}
IN_WATER = ("water chestnut", "water lily")
AT = {  # those whose place is chosen by eye
    "pandanus": [(17.2, 48.3)],  # where the path comes out, its trunk frames the sea; clear of the doors of the pool machines
    "palm": [(10.12, 2.75), (15.35, 6.7), (19.42, 11.96), (19.65, 19.0), (19.72, 23.6), (19.70, 28.2)],  # overhead beside the trail, their trunks off it
    "tree fern": [(19.32, 5.68), (19.45, 16.44), (16.72, 27.0)],
    "native gardenia": [(14.6, 48.55)],  # its scent in the evening, where the path comes out on the lawn; beside the path is no room for a crown
    "fan palm": [(9.9, 19.0)],  # one only, and off the line along which one looks through the court
    "frangipani": [(9.55, 25.3)],
}
# No climber on the garden walls: the native one that would fit (Hoya australis) has poisoned cattle. Plants stand before the wall instead: BESIDE
BEDS = [  # name, x0, x1, y0, y1, how many of each kind on 10 m2
    ("before the wall to the street", 0, 20, 0.0, 0.52, {"flax lily": 26, "mat rush": 8}),
    ("front garden", 0, 16.3, 0.8, 8.4, {"ginger": 5, "cordyline": 5, "nest fern": 5, "weevil lily": 12, "flax lily": 10, "violet": 45}),
    ("at the spring", 16.3, 20, 0.8, 8.4, {"ginger": 3, "nest fern": 7, "cordyline": 3, "weevil lily": 12, "mat rush": 4, "violet": 45}),
    (
        "along the stream",
        16.3,
        20,
        8.4,
        34.2,
        dict(ginger=5, cordyline=4, violet=40) | {"nest fern": 8, "weevil lily": 9, "mat rush": 8, "flax lily": 4},
    ),
    ("court", 6.6, 11, 14.9, 29.6, {"nest fern": 10, "weevil lily": 14, "flax lily": 6, "cordyline": 3, "violet": 55}),
    # low, so that whoever stands or sits at the edge of the terrace sees the water over them. From the table nobody has to see it: the owner said so
    ("between the dining place and the pond", 15.2, 17.8, 34.2, 42.6, {"weevil lily": 9, "mat rush": 12, "nest fern": 7, "flax lily": 26, "violet": 90}),
    ("at the pond", 13.4, 20, 42.6, 49.1, {"mat rush": 10, "ginger": 4, "weevil lily": 6, "flax lily": 9, "violet": 20}),
    ("below the terrace", 0, 13.4, 40.6, 41.7, {"flax lily": 26, "mat rush": 6, "cordyline": 4, "beach cabbage": 5}),
    ("along the neighbour at the pool", 0, 0.8, 43.0, 48.2, {"ginger": 10, "cordyline": 16, "flax lily": 22}),
    ("at the end of the garden", 0, 13.4, 48.2, 49.1, {"morning glory": 14, "flax lily": 20, "mat rush": 5}),
]
# Whoever swims looks over this bed at the sea, with the eyes a hand's width above the water. Rushes and flax lilies stood in the way, until somebody
# asked what one sees from the water. Their places stay, so that no other plant in the garden moves, and in all of them lies goat's foot
BEFORE_THE_SEA, LIES_FLAT = "at the end of the garden", "morning glory"
EYES = 0.25  # metres above the water, of somebody who swims. Assumed


def flat(part):
    """What a part covers, seen from above"""
    if abs(part["vec"][0]) + abs(part["vec"][1]) < 1e-6:
        return Polygon([p[:2] for p in part["outline"]], [[p[:2] for p in h] for h in part.get("holes") or []]).buffer(0)
    pts = [tuple(p[:2]) for p in part["outline"]]
    return MultiPoint(pts + [(x + part["vec"][0], y + part["vec"][1]) for x, y in pts]).convex_hull


def soil_of(model):
    """Where something can grow, and the roofs above it"""
    soil, other, roofs, walls = [], [], [], []
    for p in model["parts"]:
        g = flat(p)
        if g.area < 1e-4:
            continue
        top = max(q[2] + max(0.0, p["vec"][2]) for q in p["outline"])
        if p["material"] == "Soil":
            soil.append(g)
        elif p["tag"].startswith("06"):
            roofs.append(g)
        elif p["tag"][:2] in ("01", "02", "03", "05", "07", "08", "11") and top > P.land(g.centroid.y) - 0.6:
            other.append(g.buffer(0.04))
        if p["material"] in ("Wall", "Stone") and top > P.land(g.centroid.y) + 0.3:
            walls.append(g)
    if not soil:
        raise SystemExit("planting.py: this model has no soil. Is it the model of the house with its garden?")
    return unary_union(soil).difference(unary_union(other)), unary_union(roofs), unary_union(walls)


def plants(model, seed=5):
    """[kind, x, y, height, turn], the large ones first, so that small ones fill what is left"""
    r = random.Random(seed)
    soil, roofs, walls = soil_of(model)
    under, out, stand = prep(roofs), [], []
    trail = P.trail()
    # a plant whose place is chosen by eye may stand in the lawn or in the gravel beside the path as well, in its own ring of soil
    loose = [p for p in model["parts"] if p["material"] == "Grass" or p["name"].startswith(("Trail, gravel", "Bed beside the trail"))]
    lawn = unary_union([flat(p) for p in loose]).difference(unary_union([flat(p) for p in model["parts"] if p["name"].startswith("Trail, stone")]))
    FENCES[:] = [fences_of(model)]
    for kind, places in AT.items():
        for x, y in places:
            if not (soil.contains(Point(x, y)) or lawn.contains(Point(x, y))):
                raise SystemExit(f"planting.py: {kind} at {x}, {y} does not stand in soil. Choose another place for it in AT.")
            out.append((kind, x, y, round(KINDS[kind][2] * r.uniform(0.92, 1.08), 2), round(r.uniform(0, 6.28), 2)))
            stand.append((x, y, 0.35))
    for name, x0, x1, y0, y1, mix in BEDS:
        bed = soil.intersection(box(x0, y0, x1, y1)).difference(P.trail_beds())  # that one has its own plants: BESIDE
        inside, edge = prep(bed), bed.boundary
        for kind in sorted(mix, key=lambda k: -KINDS[k][3]):
            high, wide = KINDS[kind][2:4]
            want, tries = round(mix[kind] * bed.area / 10), 0
            while want and tries < 3000:
                tries += 1
                x, y = r.uniform(x0, x1), r.uniform(y0, y1)
                q = Point(x, y)
                if not inside.contains(q) or (high > 1.3 and under.contains(q)):
                    continue  # it would grow into a roof
                if any(abs(x - a) < 1.4 and math.hypot(x - a, y - b) < 0.5 * (wide * 0.42 + w) for a, b, w in stand):
                    continue
                if high > 0.3 and (edge.distance(q) < min(0.16, wide * 0.18) or walls.distance(q) < wide / 2):
                    continue  # it would hang over the way, or grow against a wall
                if high > 0.3 and trail.distance(q) < wide * 0.4:
                    continue  # on the trail nothing hangs into a face or hides the next step
                grows = LIES_FLAT if name == BEFORE_THE_SEA else kind
                out.append((grows, round(x, 3), round(y, 3), round(KINDS[grows][2] * r.uniform(0.78, 1.12), 2), round(r.uniform(0, 6.28), 2)))
                stand.append((x, y, wide * 0.42))
                want -= 1
    return out + beside_the_path(soil, walls, stand, r) + at_the_water(soil, trail, r)


# beside the path, on 10 m2 of its bed: a low green edge all along, and where the bed is widest something upright before the wall
BESIDE = {"cordyline": 7, "ginger": 5, "weevil lily": 10, "mat rush": 14, "nest fern": 8, "flax lily": 34, "violet": 110}
HIGH_ONES = 1.4  # metres between two that stand higher than the hip: groups with gaps, and no hedge


def reach(kind, high):
    """How far its leaves stand out at the height of a body. A palm has only its trunk there; the outer leaves give way to a leg, the middle does
    not; a young plant is as narrow as it is low"""
    return 0.12 if kind in ("palm", "tree fern") else KINDS[kind][3] * 0.3 * high / KINDS[kind][2]


def beside_the_path(soil, walls, stand, r):
    """The bed between the path and the garden wall, and that between the path and the stones of the pond"""
    bed, trail, out = soil.intersection(P.trail_beds()), P.trail(), []
    x0, y0, x1, y1 = bed.bounds
    inside = prep(bed)
    for kind, many in BESIDE.items():
        want, tries = round(many * bed.area / 10), 0
        while want and tries < 6000:
            tries += 1
            x, y, high = r.uniform(x0, x1), r.uniform(y0, y1), KINDS[kind][2] * r.uniform(0.62, 0.95)
            q, far = Point(x, y), reach(kind, high)
            if not inside.contains(q):
                continue
            if high > 0.9 and (trail.distance(q) < far + 0.08 or P.TRAIL_SEAT[0] - 0.9 < y < P.TRAIL_SEAT[1] + 0.3):
                continue  # a tall one leans over, and nothing tall stands where one sits
            if high > 0.35 and P.TRAIL_SEAT[0] - 0.55 < y < P.TRAIL_SEAT[1] + 0.35:
                continue  # no leaf lies on the seat
            if high > 0.3 and (trail.distance(q) < far + 0.02 or walls.distance(q) < min(0.14, far)):
                continue  # it would stand in the way, or in the wall
            if high > 0.9 and any(w > 0.9 and abs(y - b) < HIGH_ONES for _a, b, _f, w in out_of(out)):
                continue
            if any(math.hypot(x - a, y - b) < 0.55 * (far + f) + 0.05 for a, b, f, _w in out_of(out)) or any(
                math.hypot(x - a, y - b) < 0.2 for a, b, _ in stand
            ):
                continue
            out.append((kind, round(x, 3), round(y, 3), round(high, 2), round(r.uniform(0, 6.28), 2)))
            want -= 1
    y = P.TRAIL[0][1] + 0.5
    while y < P.CHAMBER[3] + 2.0:  # where the bed is narrow chance finds no place: a small one in its middle
        cut = bed.intersection(LineString([(P.WIDE - 0.9, y), (P.WIDE, y)]))
        x, high = (cut.bounds[0] + cut.bounds[2]) / 2 if not cut.is_empty else 0, round(KINDS["flax lily"][2] * r.uniform(0.6, 0.8), 2)
        q = Point(x, y)
        alone = all(abs(y - b) > 0.4 for k, _a, b, h, _t in out if h > 0.2)
        if alone and inside.contains(q) and min(trail.distance(q), walls.distance(q)) > reach("flax lily", high):
            out.append(("flax lily", round(x, 3), round(y, 3), high, round(r.uniform(0, 6.28), 2)))
        y += 0.25
    return out


def out_of(some):
    return [(x, y, reach(k, high), high) for k, x, y, high, _turn in some]


# of the pond lies under lily leaves, and with the water chestnuts about half of it. A rough model of its heat with assumed weather for Cairns: on a
# clear January day 30 degrees, on a still and muggy one 34 (with a third in shade 32 and 36). So the fish for the table is one that bears it: see
# brief.json, "stream". Keepers of rainbowfish ask for 50 to 75 percent
SHADED, LEAVES = 0.45, 0.80  # and what one plant covers, m2


BETWEEN_STONES = {"violet": 90, "weevil lily": 9, "mat rush": 12, "nest fern": 5}  # on 10 m2 of the bank, young ones, so that no edge looks laid


def at_the_water(soil, trail, r):
    """What softens the edge: small plants between the stones of the bank, and those that stand in the water. Along the path and the dining place one
    sees the water over them, so the rushes stand in groups with gaps, and not as a hedge"""
    out = []
    pools = [P.stream(a, b) for a, b, _ in P.POOLS]
    water = unary_union(pools)
    bank = soil.intersection(water.buffer(0.6))
    ways = trail.buffer(0.14).union(BRIDGE)  # the shelf begins there: rushes stand right beside the stones, in groups, and none below the bridge

    def scatter(kind, where, want, small, gap):
        x0, y0, x1, y1 = where.bounds
        inside, got = prep(where), []
        for _ in range(4000):
            if len(got) >= want:
                break
            x, y = r.uniform(x0, x1), r.uniform(y0, y1)
            if inside.contains(Point(x, y)) and all(abs(y - b) > gap or math.hypot(x - a, y - b) > gap for a, b in got):
                got.append((x, y))
        for x, y in got:
            out.append((kind, round(x, 3), round(y, 3), round(KINDS[kind][2] * r.uniform(*small), 2), round(r.uniform(0, 6.28), 2)))

    for kind, many in BETWEEN_STONES.items():
        scatter(
            kind,
            bank.difference(trail.buffer(0.05 if kind == "violet" else KINDS[kind][3] * 0.25)),
            round(many * bank.area / 10),
            (0.35, 0.65) if kind != "violet" else (0.7, 1.2),
            KINDS[kind][3] * 0.3,
        )
    for k, pool in enumerate(pools):
        shelf = pool.difference(pool.buffer(-0.26)).difference(ways)
        groups, tries = [], 0
        while shelf.area and len(groups) < round(pool.length / 4) and tries < 500:  # a group every 4 m of the bank
            tries += 1
            x0, y0, x1, y1 = shelf.bounds
            q = Point(r.uniform(x0, x1), r.uniform(y0, y1))
            if shelf.contains(q) and all(q.distance(g) > 1.2 for g in groups):
                groups.append(q)
        for g in groups:
            scatter("water chestnut", shelf.intersection(g.buffer(0.35)), r.randint(3, 6), (0.7, 1.15), 0.09)
    deep = pools[-1].buffer(-0.45)  # the last one is the pond, away from the bridge. In water this shallow the leaves keep it cool: see SHADED
    scatter("water lily", deep, max(1, round(SHADED * pools[-1].area / LEAVES)), (0.85, 1.1), 0.9)
    return out


FENCES = []
BRIDGE = box(P.E2, P.CROSS[0] - 0.15, 19.05, P.CROSS[1] + 0.15)  # to the first stone of the path. Nothing grows through its boards


def through_the_bridge(all_plants):
    """Plants that stand below the bridge and are higher than the room there. A palm beside it has its place chosen by eye"""
    room = P.M - max(level for a, b, level in P.POOLS if a < P.CROSS[1] and b > P.CROSS[0]) - 0.2
    return [(k, x, y) for k, x, y, high, _ in all_plants if k not in AT and high > room * 0.6 and BRIDGE.contains(Point(x, y))]


def fences_of(model):
    """Every fence and gate to water, and the glass around the pool, seen from above"""
    got = [flat(p) for p in model["parts"] if p["tag"].startswith("08") and p["name"].startswith(("Fence to the water", "Glass fence", "Gate to the water"))]
    if not got:
        raise SystemExit("planting.py: this model has no fence to the water. Is it the model of the house with its garden?")
    return unary_union(got)


def climbable(all_plants, fences=None):
    """Plants that carry a child, too near a fence to the water. Without fences: those of the model that plants() read last"""
    fences = FENCES[0] if fences is None else fences
    return [(k, x, y, round(fences.distance(Point(x, y)), 2)) for k, x, y, *_ in all_plants if KINDS[k][4] and fences.distance(Point(x, y)) < REACH]


def in_the_way(all_plants):
    """Plants whose crown reaches into the path at the height of a body. A palm has only its trunk there"""
    trail = P.trail()
    far = lambda x, y: trail.distance(Point(x, y))
    return [(k, x, y, round(far(x, y), 2)) for k, x, y, high, _ in all_plants if high > 0.3 and far(x, y) < reach(k, high)]


def before_the_sea(model, all_plants):
    """Plants that hide the sea from whoever swims: between the pool and the end of the garden, and higher than their eyes"""
    water = next(p for p in model["parts"] if p["name"] == "Swimming pool, water")
    x0, _, x1, y1 = flat(water).bounds
    eyes = max(q[2] + max(0.0, water["vec"][2]) for q in water["outline"]) + EYES
    ground = lambda x, y: max(
        (max(q[2] + max(0.0, p["vec"][2]) for q in p["outline"]) for p in model["parts"] if p["material"] == "Soil" and flat(p).contains(Point(x, y))),
        default=P.land(y),
    )
    return [(k, x, y) for k, x, y, high, _ in all_plants if y > y1 and x0 < x < x1 and ground(x, y) + high > eyes]


BARE = 1.2  # metres: so far one walks along the path at most with no green between it and the wall. The seat is its own reason


def bare_stretches(all_plants):
    """Where one walks beside a bare wall: (from y, to y). The owner asked for plants on the side of the trail"""
    beds = prep(P.trail_beds().buffer(0.01))
    at = sorted(y for k, x, y, high, _ in all_plants if high > 0.2 and beds.contains(Point(x, y)))
    first, last = P.TRAIL[0][1] + 0.4, P.CHAMBER[3] + 2.0  # from the bridge to where the path leaves the wall for the lawn
    ends = [first, *(y for y in at if first < y < last), last]
    seat = lambda a, b: a < P.TRAIL_SEAT[1] and b > P.TRAIL_SEAT[0]
    return [
        (round(a, 2), round(b, 2)) for a, b in zip(ends, ends[1:]) if b - a > BARE and not (seat(a, b) and b - a < BARE + P.TRAIL_SEAT[1] - P.TRAIL_SEAT[0])
    ]


def main():
    model = json.load(open(sys.argv[1]))
    got, fences = plants(model), fences_of(model)
    if "--planted" in sys.argv:
        missed = bool(climbable(got, fences))
        for what, at in (("the glass of the pool", (8.0, P.GLASS_Y - 0.6)), ("the glass on the side of the pond", (P.TURN_X + 0.5, 45.0))):
            wrong = [(k, *at, *more) if k == "pandanus" else (k, x, y, *more) for k, x, y, *more in got]
            ok = len(climbable(wrong, fences)) == len(climbable(got, fences)) + 1
            missed |= not ok
            print("noticed" if ok else "MISSED", f"  the pandan stands beside {what}")
        ok = len(in_the_way([*got, ("native gardenia", 19.70, 25.5, 3.1, 0.0)])) == len(in_the_way(got)) + 1
        print("noticed" if ok else "MISSED", "  a small tree stands 0.2 m beside the path")
        reeds = through_the_bridge([*got, ("water chestnut", 18.3, 20.9, 0.7, 0.0)])
        print("noticed" if reeds else "MISSED", "  rushes grow through the boards of the bridge")
        missed |= not reeds
        gone = bare_stretches([q for q in got if not 36.0 < q[2] < 38.0])
        print("noticed" if gone else "MISSED", "  nothing grows beside two metres of the path")
        rushes = before_the_sea(model, [*got, ("mat rush", 6.0, 48.6, 0.8, 0.0)])
        print("noticed" if rushes else "MISSED", "  a rush stands between the pool and the sea")
        return missed or not ok or not gone or not rushes
    bad, hang, bare = climbable(got, fences), in_the_way(got) + [(*q, 0.0) for q in through_the_bridge(got)], bare_stretches(got)
    hidden = before_the_sea(model, got)
    for k, about in KINDS.items():
        if n := sum(q[0] == k for q in got):
            print(f"{n:5} {about[1]:26} {about[0]}")
    print(*(f"{k} at {x}, {y}: {far} m beside the path, and its leaves stand in it" for k, x, y, far in hang), sep="\n")
    print(*(f"{k} at {x}, {y}: hides the sea from whoever swims" for k, x, y in hidden), sep="\n")
    print(*(f"the path runs beside a bare wall from y {a} to {b}" for a, b in bare), sep="\n")
    print(
        f"=> {len(got)} plants; {len(bad)} that a child could climb near a fence to the water; {len(hang)} in the way; {len(bare)} bare stretches along the path; "
        f"{len(hidden)} between a swimmer and the sea",
        bad or "",
    )
    if len(sys.argv) > 2:
        json.dump(got, open(sys.argv[2], "w"))
    return bool(bad or hang or bare or hidden)


if __name__ == "__main__":
    sys.exit(main())
