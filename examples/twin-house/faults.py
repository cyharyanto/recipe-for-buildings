"""Faults that are planted in the model to see whether the checks notice them. Most of them really happened while this house was
drawn, and several passed the checks of that day."""


def pick(parts, start, group="Unit A"):
    return [p for p in parts if p["group"].startswith(group) and p["name"].startswith(start)]


def move(start, dx=0.0, dy=0.0, dz=0.0, group="Unit A", tilt=0.0):
    """tilt: how much higher it gets for each metre away from the house."""

    def change(parts):
        hit = pick(parts, start, group)
        for p in hit:
            for ring in [p["outline"], *p["holes"]]:
                ring[:] = [(x + dx, y + dy, z + dz - tilt * y) for x, y, z in ring]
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
    (
        "an outdoor unit stands beside the balcony rail, as a step for a child",
        move("AC outdoor unit 1", dy=-0.85),
        "nothing to climb on stands near a balcony rail",
    ),
    (
        "the hatch to the roof space opens under a beam",
        move("Hatch to the roof space", dy=0.65),
        "a person on a ladder gets through the hatch to the roof space",
    ),
    ("one part of the handrail is missing at the turn", remove("Stair handrail 4"), "one unbroken handrail runs from the first step to the hall"),
    (
        "the sofa stands in the way from the front door",
        move("Reception sofa", dx=-1.35, group="Guest reception"),
        "a wide route leads from the front door to every part of the ground floor",
    ),
    ("a wall crosses into the earthquake gap", move("Side wall", dx=-0.05), "all that moves in an earthquake keeps the gap to both lines"),
    ("a switch hangs in the air", move("S2 switch", dy=0.60), "every device sits on a wall or ceiling"),
    ("the outdoor unit in the yard has come off its wall", move("AC outdoor unit 5", dy=0.30), "nothing floats, today"),
    ("a pipe runs through a column", move("Kondensat AC2 #4", dy=1.05), "no two solids share space, today", "chased in"),
    ("a pillar has been taken out", remove("Column C3"), "the pillars stay"),
    ("a wall closes the bay between the halves", move("Border wall, back bay", dy=-3.0), "the bay between the halves is open today"),
    ("the ceiling hangs lower in one half", move("Ground floor ceiling", dz=-0.15), "the ground floor has one flat ceiling that hides every beam"),
    ("one turning step is missing", remove("Stair winder 2"), "the stair turns with winders in its middle"),
    ("the television stands across the room", move("TV", dx=2.0, group="Unit B"), "the television stands at the wall between the halves"),
    ("all seats stand in the left half", move("Reception sofa", dx=-1.6, group="Guest reception"), "a reception for guests lies across both halves"),
    ("an outdoor unit shows above the rail", move("AC outdoor unit 2", dz=0.6), "the outdoor units of the front are hidden behind the balcony rail"),
    ("the glass doors to the yard are gone", remove("Glass doors to the garden"), "only glass doors lead to the yard"),
    ("the front wall stands in the setback", move("Front bedroom wall", dy=-0.4), "no wall stands in the setback"),
    ("a wardrobe stands in the way of the bed", move("Bedroom 2 wardrobe", dy=-0.75), "every room can be entered and used with its door open"),
    ("the carport runs towards the house", move("Carport paving 3", tilt=0.06), "ground, yard, balconies and canopies fall away from the house"),
    ("the end wall of the hall stands in a doorway", move("Upper wall, end of hall", dy=-0.10), "no wall or column stands in a doorway"),
    ("a wall has a skin without thickness", skin_without_thickness, "no solid has a skin without thickness"),
]
