"""Faults that are planted in the model to see whether house_checks.py notices them. Most of them really happened while this house was
drawn, and several passed the checks of that day."""


def pick(parts, start, group="Unit A"):
    return [p for p in parts if p["group"].startswith(group) and p["name"].startswith(start)]


def move(start, dx=0.0, dy=0.0, dz=0.0, group="Unit A"):
    def change(parts):
        hit = pick(parts, start, group)
        for p in hit:
            for ring in [p["outline"], *p["holes"]]:
                ring[:] = [(x + dx, y + dy, z + dz) for x, y, z in ring]
        return len(hit)

    return change


def remove(start):
    def change(parts):
        hit = pick(parts, start)
        for p in hit:
            parts.remove(p)
        return len(hit)

    return change


def skin_without_thickness(parts):
    """Two edges that differ by a rounding error leave a spike in an outline. The first three-dimensional drawings had sixteen."""
    slab = next(p for p in parts if p["name"] == "Front bedroom wall")
    (x0, y0, z0), (x1, y1, z1) = slab["outline"][:2]
    slab["outline"].insert(1, (x1 + (x1 - x0) * 0.2, y1 + (y1 - y0) * 0.2, z1 + (z1 - z0) * 0.2))
    return 1


FAULTS = [
    ("an outdoor unit stands beside the balcony rail, as a step for a child", move("AC outdoor unit 1", dy=-0.85), "nothing to climb on"),
    ("the hatch to the roof space opens under a beam", move("Hatch to the roof space", dy=0.65), "a person on a ladder"),
    ("one part of the handrail is missing at the turn", remove("Stair handrail 4"), "unbroken handrail"),
    ("the sofa stands in the way from the front door", move("Reception sofa", dx=-1.35, group="Guest reception"), "wide route"),
    ("a wall crosses into the earthquake gap", move("Side wall", dx=-0.05), "keeps 75 mm"),
    ("a switch hangs in the air", move("S2 switch", dy=0.60), "devices sit on a wall"),
    ("the outdoor unit in the yard has come off its wall", move("AC outdoor unit 5", dy=0.30), "nothing floats, today"),
    ("a pipe runs through a column", move("Kondensat AC2 #4", dy=1.05), "no two solids share space, today"),
    ("a wall has a skin without thickness", skin_without_thickness, "skin without thickness"),
]
