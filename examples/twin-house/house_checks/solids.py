"""Bodies are closed, share space only for a reason, and hang together."""

from checking import Excused, Seen, check
from measure import folds_back

from .contacts import SLEEVE, base_building
from .view import AFTER, TODAY


@check("every solid is closed", serves=["others-can-go-on"])
def closed(house):
    yield Seen(f"{len(house)} solids")
    yield from house.open_edges
    yield from (s.name for s in house if not s.mesh.is_watertight or s.mesh.volume <= 0)


@check("no solid has a skin without thickness", serves=["others-can-go-on"])
def no_skins(house):
    yield Seen(f"{len(house)} solids")
    yield from sorted({f"{s.group} | {s.name}" for s in house if folds_back(s.mesh)})


def clashes(house, state):
    for a, b, reason, bounds, volume in house.contacts.among(house.then(state)):
        if reason is None:
            yield f"{a.group[:6]} {a.name}  x  {b.name}: {volume * 1e6:.1f} cm3 at {bounds.mean(0).round(2).tolist()}"


def meant(house, state):
    shared = [(a, b, reason, volume) for a, b, reason, _, volume in house.contacts.among(house.then(state)) if reason]
    yield Seen(f"{len(shared)} pairs share space for a reason")
    yield from (Excused(reason, f"{a.name} and {b.name}, {volume * 1000:.1f} l", volume) for a, b, reason, volume in shared)


@check("no two solids share space, today", serves=["one-home-two-later", "doors-and-rooms", "services-of-today"])
def apart_today(house):
    yield from meant(house, TODAY)
    yield from clashes(house, TODAY)


@check("no two solids share space, after the split", serves=["one-home-two-later"])
def apart_after(house):
    yield from meant(house, AFTER)
    known = set(clashes(house, TODAY))
    yield from (c for c in clashes(house, AFTER) if c not in known)


def hanging(house, there):
    yield Seen(f"{len(there)} solids")
    yield from (f"these touch nothing else: {', '.join(names[:4])}" for names in house.contacts.loose(there))


@check("nothing floats, today")
def held_today(house):
    yield from hanging(house, house.then(TODAY))


@check("nothing floats, after the split", serves=["one-home-two-later"])
def held_after(house):
    yield from hanging(house, house.then(AFTER))


@check("the base building stands complete with the facade hidden", serves=["facade-is-a-layer"])
def base_stands(house):
    yield from hanging(house, base_building(house))


@check("sleeves through tie beams stand clear of columns and main bars", serves=["safe-in-an-earthquake"])
def sleeves(house):
    """In the middle of the depth, outside the zones of close hoops, and never through a footing or a column."""
    columns = house.left.starting("Column")
    found, seen = set(), set()
    for state in (TODAY, AFTER):
        for a, b, reason, bounds, _ in house.contacts.among(house.then(state)):
            if reason != SLEEVE:
                continue
            pipe, beam = (a, b) if house.pipes.is_one(a) else (b, a)
            run = house.pipes.run(pipe)
            seen.add((run["name"], beam.name))
            unit = house.left if beam.group.startswith(house.left.name) else house.right
            place = (unit.x(bounds.mean(0)[0]), bounds.mean(0)[1])
            along = 0 if beam.name.split()[2][0] in "1234" else 1  # beams on a numbered line run along x
            across, z, size = 1 - along, bounds[:, 2].mean(), run["d"]
            in_line = [c for c in columns if c.lo[across] - 0.1 < place[across] < c.hi[across] + 0.1]
            clear = min((max(c.lo[along] - place[along], place[along] - c.hi[along]) for c in in_line), default=9)
            what = f"{run['name']} through {beam.name}"
            if clear < 1.0 - 1e-3 and size > 0.05:
                found.add(f"{what}: {clear:.2f} m from a column, 1.00 needed")
            if z - size / 2 < -0.45 + 0.12 or z + size / 2 > 0.05 - 0.07:
                found.add(f"{what}: at {z:.2f}, too near the top or bottom bars")
            if size > 0.5 / 3:
                found.add(f"{run['name']}: larger than a third of the beam")
    yield Seen(f"{len(seen)} sleeves")
    yield from sorted(found)
