"""The plan of a half as data: rooms, walls, openings. Both halves are the same, turned over at the border; what differs between today and later says so.

u is the distance from the border and y from the street, in metres. Drawings, checks, climate and quantities all read this.
"""

import dataclasses

from levels import BACK, EDGE, F1, F2, FRONT, IN, OUT, SLAB1, SLAB2, STAIR

T, P = 0.13, 0.10  # outer walls and partitions, plaster included
ENTRY = 4.50  # the front wall beside the porch
HOOD = 5.00  # the wall before the car: the 5 m of the car place end here, and nothing stands out of it
DUCT = (3.46, 4.44)  # in that wall lie the pipes of the bath, behind a cover on the side of the car
FACE = 5.155  # the board before those pipes, which carries the basin and the toilet
SOFFIT = SLAB2 - 0.45  # underside of the beams above the ground floor
CEIL1, CEIL_KITCHEN, CEIL_BATH, CEIL2 = 2.85, 2.80, 2.70, 6.20  # undersides of the ceilings
TOP2 = 6.24  # underside of the roof beams


CEILING = {
    "front": CEIL1,
    "middle": CEIL1,
    "kitchen": CEIL_KITCHEN,
    "bedroom": CEIL_KITCHEN,
    "bath": CEIL_BATH,
    "bay": CEIL1,
    "hall": CEIL2,
    "wash": CEIL2,
    "upper bath": CEIL2,
    "upper front": CEIL2,
    "upper back": CEIL2,
    "upper bay": CEIL2,
}  # of each room


@dataclasses.dataclass(frozen=True)
class Room:
    id: str
    name: str  # on the drawings
    use: str  # living, bedroom, kitchen, bath, way
    floor: float
    parts: tuple  # rectangles u0, u1, y0, y1

    @property
    def area(self):
        return sum((b - a) * (d - c) for a, b, c, d in self.parts)


ROOMS = [
    Room("front", "Ruang tamu", "living", F1, ((IN + T, 2.75, ENTRY + T, HOOD + T), (IN + T, 3.20, HOOD + T, 7.32))),
    Room("middle", "Ruang tengah", "living", F1, ((IN + T, STAIR[0], 7.32, 9.38), (STAIR[0], 2.65, 9.28, 9.38))),
    Room("kitchen", "Dapur & makan", "kitchen", F1, ((IN + T, 2.65, 9.38, BACK - T),)),
    Room("bath", "KM akses", "bath", F1, ((3.30, OUT - T, HOOD + T, 7.22),)),
    Room("bedroom", "Kamar bawah", "bedroom", F1, ((2.75, OUT - T, 9.38, BACK - T),)),
    Room("bay", "Tangga", "way", F1, ((STAIR[0], OUT - T, 7.32, 9.28),)),
    Room(
        "hall",
        "Selasar atas",
        "way",
        F2,
        (
            (IN + T, STAIR[0], 7.15, 9.35),
            (STAIR[0], OUT - T, 7.15, 7.30),
            (STAIR[0], OUT - T, STAIR[2] + 0.005, 9.35),
            (IN + T, 2.35, 9.35, 9.45),
            (1.35, 2.35, 9.45, 10.45),
        ),
    ),
    Room("wash", "Cuci", "way", F2, ((IN + T, 1.25, 9.45, 10.45),)),
    Room("upper bath", "KM atas", "bath", F2, ((IN + T, 2.35, 10.55, BACK - T),)),
    Room("upper front", "Kamar depan", "bedroom", F2, ((IN + T, OUT - T, FRONT + T, 7.05),)),
    Room("upper back", "Kamar belakang", "bedroom", F2, ((2.45, OUT - T, 9.45, BACK - T),)),
    Room("upper bay", "Atas tangga", "way", F2, ((STAIR[0], OUT - T, STAIR[1], STAIR[2]),)),
]
ROOM = {r.id: r for r in ROOMS}


@dataclasses.dataclass(frozen=True)
class Opening:
    """A door or window. a, b along its wall; z0, z1 above the floor of its storey."""

    name: str
    a: float
    b: float
    z0: float
    z1: float
    kind: str  # entrance, hinged, sliding, garden, window, high, gap, wardrobe
    rooms: tuple = ()  # what lies on its two sides
    hinge: str = "a"  # at which end a leaf turns
    into: str = ""  # front, back, in, out: where it opens to


@dataclasses.dataclass(frozen=True)
class Wall:
    name: str
    along: str  # "u": runs along the street; "y": from the street to the back
    at: tuple  # its two faces
    span: tuple
    z: tuple
    openings: tuple = ()
    mat: str = "Wall"


def W(name, along, at, span, z, *openings, mat="Wall"):
    return Wall(name, along, at, span, z, openings, mat)


LOW, HIGH = (SLAB1, SOFFIT - 0.02), (SLAB2, TOP2 - 0.02)  # 20 mm stay open under the beams, so that the frame can move
UNDER_SLAB, UNDER_ROOF = (SLAB1, SLAB2 - 0.15), (SLAB2, 6.21)
SHUT = {"front": (4.95, 6.75), "back": (9.60, 12.05), "upper": (7.45, 8.35)}  # where both halves are open to each other today

WALLS = [
    W("Dinding batas bawah", "y", (IN, IN + T), (ENTRY, 6.95), LOW, Opening("bukaan depan", *SHUT["front"], 0, 9, "gap", ("front", "other half"))),
    W("Dinding batas bawah belakang", "y", (IN, IN + T), (7.35, 12.20), LOW, Opening("bukaan belakang", *SHUT["back"], 0, 9, "gap", ("kitchen", "other half"))),
    W("Dinding tetangga bawah", "y", (OUT - T, OUT), (HOOD, 6.95), LOW),
    W("Dinding tetangga bawah belakang", "y", (OUT - T, OUT), (7.35, 12.20), LOW),
    W(
        "Dinding masuk",
        "u",
        (ENTRY, ENTRY + T),
        (IN, 2.88),
        UNDER_SLAB,
        Opening("J1", 0.35, 1.25, 0.0, 2.4, "tall", ("front", "outside")),
        Opening("P1", 1.45, 2.65, 0, 2.1, "entrance", ("front", "outside"), "a", "back"),
    ),
    W("Dinding samping teras", "y", (2.75, 2.88), (ENTRY + T, HOOD), UNDER_SLAB),
    W(
        "Dinding depan mobil",
        "u",
        (HOOD, HOOD + T),
        (2.75, OUT),
        UNDER_SLAB,
        Opening("lubang pipa", *DUCT, 0, 9, "duct", ("bath", "outside")),
        Opening("J2", 4.60, 5.50, 1.7, 2.3, "high", ("bath", "outside")),
    ),
    W("Dinding KM", "y", (3.20, 3.30), (HOOD + T, 7.22), UNDER_SLAB, Opening("P2", 6.10, 7.00, 0, 2.1, "sliding", ("front", "bath"), "a", "out")),
    W("Dinding KM belakang", "u", (7.22, 7.32), (3.20, 5.50), LOW),
    W(
        "Dinding kamar bawah",
        "u",
        (9.28, 9.38),
        (2.65, OUT - T),
        (SLAB1, SLAB2 - 0.42),
        Opening("lemari bawah tangga", 3.32, 5.52, 0, 1.40, "wardrobe", ("bedroom", "bay")),
    ),
    W("Dinding dapur", "y", (2.65, 2.75), (9.38, BACK - T), UNDER_SLAB, Opening("P3", 9.50, 10.40, 0, 2.1, "sliding", ("kitchen", "bedroom"), "b", "out")),
    W(
        "Dinding belakang",
        "u",
        (BACK - T, BACK),
        (0.50, 5.50),
        LOW,
        Opening("P4", 0.55, 1.45, 0, 2.1, "garden", ("kitchen", "outside"), "a", "back"),
        Opening("J3", 1.60, 2.50, 0.9, 2.1, "window", ("kitchen", "outside")),
        Opening("P9", 3.05, 3.95, 0, 2.1, "garden", ("bedroom", "outside"), "b", "back"),
        Opening("J4", 4.05, 4.95, 0.6, 2.1, "window", ("bedroom", "outside")),
    ),
    W("Dinding batas atas", "y", (IN, IN + T), (3.75, 6.95), HIGH),
    W("Dinding batas atas belakang", "y", (IN, IN + T), (7.35, 12.20), HIGH, Opening("bukaan atas", *SHUT["upper"], 0, 2.1, "gap", ("hall", "other half"))),
    W("Dinding tetangga atas", "y", (OUT - T, OUT), (3.75, 6.95), HIGH),
    W("Dinding tetangga atas belakang", "y", (OUT - T, OUT), (7.35, 12.20), HIGH),
    W(
        "Dinding depan atas",
        "u",
        (FRONT, FRONT + T),
        (0.50, 5.50),
        HIGH,
        Opening("P5", 0.65, 1.55, 0, 2.1, "garden", ("upper front", "outside"), "a", "back"),
        Opening("J5", 1.70, 2.60, 0.9, 2.1, "window", ("upper front", "outside")),
        Opening("J6", 3.30, 5.10, 0.9, 2.1, "window", ("upper front", "outside")),
    ),
    W(
        "Dinding kamar depan",
        "u",
        (7.05, 7.15),
        (IN + T, OUT - T),
        HIGH,
        Opening("P6", 1.30, 2.20, 0, 2.1, "hinged", ("upper front", "hall"), "b", "front"),
        Opening("angin P6", 1.30, 2.20, 2.2, 2.6, "vent", ("upper front", "hall")),
    ),
    W("Dinding ruang cuci", "u", (9.35, 9.45), (2.35, OUT - T), HIGH),
    W("Dinding cuci", "y", (1.25, 1.35), (9.45, 10.45), UNDER_ROOF),
    W("Dinding KM atas", "u", (10.45, 10.55), (IN + T, 2.45), UNDER_ROOF, Opening("P7", 1.45, 2.25, 0, 2.1, "hinged", ("upper bath", "hall"), "a", "front")),
    W(
        "Dinding kamar belakang",
        "y",
        (2.35, 2.45),
        (9.45, BACK - T),
        UNDER_ROOF,
        Opening("P8", 9.50, 10.40, 0, 2.1, "hinged", ("hall", "upper back"), "a", "out"),
        Opening("angin P8", 9.50, 10.40, 2.2, 2.6, "vent", ("hall", "upper back")),
    ),
    W(
        "Dinding belakang atas",
        "u",
        (BACK - T, BACK),
        (0.50, 5.50),
        HIGH,
        Opening("J7", 1.60, 2.20, 1.5, 2.1, "high", ("upper bath", "outside")),
        Opening("J8", 3.90, 5.40, 0.9, 2.4, "window", ("upper back", "outside")),
    ),
]
HATCHES = [  # ways to what lies above a ceiling: name, room, middle (u, y), size, underside of the ceiling
    ("Pintu plafon KM bawah", "bath", (3.80, 6.25), (0.60, 0.60), CEIL_BATH),
    ("Pintu plafon dapur 1", "kitchen", (1.06, 11.85), (0.60, 0.60), CEIL_KITCHEN),
    ("Pintu plafon dapur 2", "kitchen", (2.10, 9.95), (0.60, 0.60), CEIL_KITCHEN),
    ("Pintu ruang atap", "hall", (1.00, 8.95), (0.66, 0.60), CEIL2),
]
assert EDGE - 0.125 >= STAIR[2] - 1e-9  # the beam behind the stair stays beside its opening

# how much of an opening lets air through when it is open, and light through its glass
AIR = {"tall": 0.45, "window": 0.45, "high": 0.60, "garden": 0.90, "entrance": 0.90, "gap": 1.0, "vent": 0.7}
GLASS = {"tall": 0.82, "window": 0.80, "high": 0.75, "garden": 0.75}


def openings(kinds=None, room=None):
    """[(wall, opening)], of these kinds or at this room"""
    return [(w, o) for w in WALLS for o in w.openings if (kinds is None or o.kind in kinds) and (room is None or room in o.rooms)]
