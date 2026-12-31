"""The stream house as numbers: levels, lines, rooms, walls, water, roofs. Metres. x runs from left to right as seen from the street,
y from the street (0) to the back boundary (50), z is 0 on the street. A sketch for taste: only the ways through it were tested, with walk.py."""

import dataclasses
import json
import math
import pathlib
import random

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = pathlib.Path(__file__).resolve().parent
PLOT = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["plot"]
WIDE, DEEP = PLOT["size"]["value"]
FALL = PLOT["fall"]["value"]
SEA = PLOT["strip"]["value"]["sea"]
COAST = PLOT["coast"]["value"]
land = lambda y: -FALL * y if y <= DEEP else -FALL * DEEP + (y - DEEP) * (SEA + FALL * DEEP) / COAST  # as it lies today

# ---- three terraces
A, M, D = 0.20, -0.55, -1.30  # arriving, sleeping, living at the water
U = 1.80  # the upper room, above kitchen and living
COURT, GARDEN = M - 0.10, -2.20  # the garden lies near the natural ground, so that walls along the boundary stay under 2 m
EAVES = {A: 2.95, M: 2.15, D: 1.45, U: 4.35}  # each terrace has its own roof. The front one is high enough for a ceiling of 2.65 under its timbers
# ---- the roof lies on its walls, from the sheet downwards: sheet, batten, rafter or top chord, plate, bond beam, wall. This is the one home of the levels
SHEET = 0.10  # the sheet with its battens, above the plane of the roof. The plane is the top of the rafters
RAFTER_SEAT = 0.19  # the rafter below the plane: walls, their plates and bond beams end under it
LINING = 0.012  # boards under the rafters, where one looks up into the roof
CLEAR = 2.65  # flat ceilings, above the floor of the room
SLOPE = 0.45
# lines across the plot
W0, W1, W2, E0, E1, E2 = 2.00, 5.45, 6.62, 10.95, 14.90, 16.40  # gutters stay 1.5 m from the boundary
# between helper and bath, bath 1 and 2, bath and door beside the stream, reception and entrance, upper hall and bath, WC at the dining place and steps
HELP, BATHS, BATH, ENTRY, HALL, POWDER = 4.85, 3.77, 13.72, 12.30, 8.82, 13.60
FRONT, F1, BACK = 8.4, 14.9, 39.4
WEST2, EAST2 = 26.6, 28.6  # where the middle terrace ends on both sides of the court
KITCHEN, DINING = 29.6, 30.2  # where the lower terrace begins behind the court and at the stream
RAMPS = (11.0, 20.0, 21.7, 30.7)  # first ramp, resting place, second ramp
CROSS = (20.0, 21.7)  # the way across the court, from the resting place to the children
T, STONE, LIGHT = 0.11, 0.20, 0.14  # studs of 90 with 10 mm board on both sides; blocks of 190 with 10 mm render
RENDER, JAMB = 0.01, 0.05  # what lies on a block wall, and what the frame of a door takes from its opening
LIP, PAVED = (
    0.005,
    0.05,
)  # how much lower the terrace lies than the floor, and how much higher the stones of the court than its soil. Paving stays 50 mm below the floors; the soil of the court lies only 100 mm below them, under a step of timber, and is drained
MACHINE_FLOOR = 0.255  # the room for the machines: 60 mm above the paving outside, with a sill, so that no rain reaches what stands in it
DOOR, DOOR_HEAD, LEAF = (
    0.92,
    2.10,
    {0.92: 0.87, 0.97: 0.92},
)  # an opening, its height, and the leaf of the shops that hangs in it: 870 x 2040, so that 820 stay clear
# The axes. What one passes on one way has its middle on one line, and takes it from here: `details.py` measures that on the model
ARRIVE = (ENTRY + E1) / 2  # pavement, gate, small roof, path, porch, front door
ACROSS = sum(CROSS) / 2  # resting place, bridge and its gate, way across the court, door to the suites
TO_THE_SEA = (W2 + E0) / 2  # court, living room, upper room, gate and steps of the swimming pool
UP = 7.80  # the stair and the door of the upper room
CAR_GATE = (1.45, 6.95)  # a bin of 580 passes beside the first car, and the gate finds room to slide aside
GATE_WIDE = 1.6  # with a pier of 0.2 on both sides the gatehouse is 2.0 wide
SIDE = ARRIVE + GATE_WIDE / 2 + 0.1  # the fence beside the path
about = lambda middle, wide: (round(middle - wide / 2, 3), round(middle + wide / 2, 3))


def gallery(y):
    a, b, c, d = RAMPS
    if y <= a:
        return A
    if y < b:
        return A + (M - A) * (y - a) / (b - a)
    if y <= c:
        return M
    return M + (D - M) * (y - c) / (d - c) if y < d else D


# ---- rooms: name, x0, x1, y0, y1, floor
ROOMS = {
    "Laundry, technical": (W0, W2, FRONT, 11.0, A),
    "Helper": (W0, HELP, 11.0, F1, A),
    "Helper's bath": (HELP, W2, 11.0, 13.4, A),
    "Reception": (W2, ENTRY, 9.9, F1, A),
    "Entrance": (ENTRY, E1, 9.9, F1, A),
    "Guests": (E0, E1, F1, 18.25, M),
    "Guests' bath": (E0, BATH, 18.25, 20.0, M),
    "Grandparents' bath": (E0, BATH, 21.7, 24.2, M),
    "Grandparents": (E0, E1, 24.2, EAST2, M),
    "Suite 1": (W0, W1, F1, 19.5, M),
    "Bath 1": (W0, BATHS, 19.5, 22.0, M),
    "Bath 2": (BATHS, W1, 19.5, 22.0, M),
    "Suite 2": (W0, W1, 22.0, WEST2, M),
    "Second kitchen": (W0, W1, WEST2, 29.9, D),
    "WC": (W0, W1, 29.9, 31.6, D),
    "Parents' bath, dressing": (W0, 5.42, 31.6, 35.0, D),
    "Parents": (W0, W2, 35.0, BACK, D),
    "WC at the dining place": (E0, POWDER, EAST2, 30.2, D),
    "Lobby at the dining place": (POWDER + 0.12, E1, EAST2, 30.2, D),
    "Hall of the guests": (BATH, E1, 18.25, 20.0, M),
    "Hall of the grandparents": (BATH, E1, 21.7, 24.2, M),
    "Closed way": (W1, W2, F1, 26.6, M),
    "Way of the parents": (5.42, W2, 31.6, 35.0, D),
    "Kitchen": (W2, E0, KITCHEN, 33.6, D),
    "Living": (W2, E0, 33.6, BACK, D),
    "Dining, half outside": (E0, E2, DINING, BACK, D),
    "Upper room": (W2, E0, 31.5, 37.9, U),
    "Upper hall": (W2, HALL, KITCHEN, 31.5, U),
    "Upper bath": (HALL, E0, KITCHEN, 31.5, U),
    "Balcony": (W2, E0, 37.9, BACK, U),
}
COOL = (
    "Helper",
    "Reception",
    "Entrance",
    "Guests",
    "Grandparents",
    "Suite 1",
    "Suite 2",
    "Parents' bath, dressing",
    "Parents",
    "Kitchen",
    "Living",
    "Upper room",
    "Upper hall",
)
WAYS_INSIDE = ("Lobby at the dining place", "Hall of the guests", "Hall of the grandparents", "Closed way", "Way of the parents")
OUTDOOR_ROOMS = ("Dining, half outside", "Balcony")  # named as rooms, and open to the weather
COOL_WAY = (W1, W2, F1, 31.6)  # the closed way along the court belongs to the cool rooms
COURT_AT = (W2, E0, F1, KITCHEN)


# what covers the walls of the wet rooms and of the laundry, all of it sealed and wiped clean
WET_WALLS = (
    "tiles to 2.10 m on both walls of every shower (to 1.75 m below a high window) and where water splashes behind hobs and sinks; "
    "every other wall face: lime plaster rubbed with olive oil soap; ceilings: board for wet rooms"
)

# the finish of its own that the inner face of the timber walls of the upper storey has: the drawings and the specification read it here
BATH_TILES = 1.20  # how high the tiles of the upper bath stand; the lining begins above them
LINED = 0.012
LINING_BOARDS = "upright tongue-and-groove boards of 12 mm, painted pale eucalypt green, matt; skirting and trims of the openings stay timber"

# what the finishes and products have to do that no drawing shows: the specification reads it here
STORM = (
    "every glass door, sliding pane and louvre carries a stated rating for the wind and the flying debris of cyclone region C, or a shutter before it: "
    "the supplier shows the test report, the certifier accepts it before it is fitted. The two doors of the laundry, which is the shelter, are solid, "
    "with steel in them and bolts at top and bottom: the engineer of record proves them"
)
CARRIED_IN = "sofas come in two parts, and the top of the long table in two halves joined under the runner; the doors of the fridge come off on the way in"
IN_PARTS = dict(sofa=2, table_top=2, fridge_doors_off=True)  # the same, for who tries the way (living_checks.py)
LIFTED_FOR = ()  # beds that a stretcher would reach only with a sliding pane lifted out: none may, nobody lifts a pane at night
# ---- the bank between the dining place and the pond: a bed as far below the floor as a seat is high. One sits on the edge of the terrace with the
# feet between the plants, and whoever steps over it in the dark falls 0.45 m into leaves and not 1.1 m into water. (A wall as high as a seat stood here
# for one day: from the path it was 1.5 m of bare stone, and made the pond a pit)
BANK_BED = D - 0.45
BANK_WIDE = 0.36


# ---- walls: axis, its line, from, to, floor, openings (from, to, sill, head, what), what it is made of
@dataclasses.dataclass(frozen=True)
class Wall:
    way: str  # "x" runs along x at y = at; "y" runs along y at x = at
    at: float
    a: float
    b: float
    floor: float
    openings: tuple = ()
    mat: str = "Wall"
    t: float = T
    top: float | None = None  # where the wall ends, when not at the ceiling of its terrace

    @property
    def lo(self):
        """Where the wall begins across its own line. The outer walls to the street and to the sea end at theirs; every other one has its line in its middle"""
        return self.at if self.way == "x" and self.at == FRONT else self.at - self.t if self.way == "x" and self.at == BACK else self.at - self.t / 2


O = lambda a, b, what, sill=0.0, head=2.4: (a, b, sill, head, what)
about_ = lambda c, w: (round(c - w / 2, 3), round(c + w / 2, 3))
# a door opens to the sea, or to the left. With ", back" it opens to the street, or to the stream
door = lambda c, how="": O(
    *about_(c, DOOR), "door" + how, 0, DOOR_HEAD
)  # by its middle. how: ", other side" hangs it at the far end, ", back" lets it open the other way
slide = lambda c: O(*about_(c, DOOR), "slide", 0, DOOR_HEAD)  # slides into the wall. The wall beside it is as long as the door
glass = lambda c, w: O(*about_(c, w), "glass", 0, 2.4)  # w: one of the widths of the shops
# louvres whose winder sits at the far jamb, because a corner of the counter stands before the near one
FAR_WINDER = ((2.0, 26.95),)  # (line of the wall, start of the opening)
louvre = lambda a, b: O(a, b, "louvre", 0.95, 2.40)  # blades of 152 mm: heights go in steps of 140
high = lambda a, b: O(a, b, "high", 1.79, 2.40)
MID, WING = (W1 + W2) / 2, 16.90  # the way along the suites: its middle, and the door that closes it towards the entrance
WALLS = [
    # arriving
    Wall(
        "x", FRONT, W0, W2, A, (O(2.7, 4.5, "storm", 1.79), door(MID)), "Stone", STONE
    ),  # no glass in this room: in a cyclone everybody finds a place here, behind shutters of steel
    Wall("y", W0, FRONT, F1, A, (O(9.54, 10.75, "storm", 0.95), O(12.4, 14.75, "louvre", 1.51, 2.40)), "Stone", STONE),
    Wall("x", 11.0, W0, W2, A, (door(3.45, ", other side"),)),
    Wall("y", HELP, 11.0, F1, A, (slide(12.55), door(14.10))),
    Wall("x", 13.4, HELP, W2, A, ()),
    Wall("y", W2, FRONT, F1, A, (door(9.24, ", back"), O(13.6, 14.6, "gap"))),
    Wall("x", 9.9, W2, ENTRY, A, (O(7.0, 9.1, "louvre", 0, 2.43), glass(10.6, 2.41)), "Stone", STONE),
    Wall("x", 9.9, ENTRY, E1, A, (O(*about_(ARRIVE, 1.25), "front door"),), "Timber"),
    Wall("x", F1, W0, W2, A, (O(about_(MID, DOOR)[0] - 0.04, about_(MID, DOOR)[1], "gap", 0, DOOR_HEAD - 0.06),)),  # the hand rail passes the jamb
    Wall("x", WING, W1, W2, M, (door(MID, ", other side"),)),  # at the foot of the steps, so that nobody opens a door over them
    Wall("x", F1, W2, E0, A, (glass(TO_THE_SEA, 3.598),)),
    Wall("x", F1, E0, E1, A, (), "Stone", STONE),
    Wall("y", E1, 9.9, F1, A, (door(10.50, ", other side"), O(11.9, 14.4, "louvre", 0.67))),
    # sleeping, on the side of the stream
    Wall("y", E0, F1, 20.0, M, (glass(16.7, 2.17), high(18.8, 19.6)), "Stone", STONE),
    Wall("y", E1, F1, 20.0, M, (O(15.4, 17.9, "louvre", 0.39),), "Stone", STONE),
    Wall("x", 18.25, E0, E1, M, (O(*about_(14.29, 0.92), "gap"),)),
    Wall("y", BATH, 18.25, 20.0, M, (door(19.30, ", other side"),)),
    Wall("x", 20.0, E0, E1, M, (high(11.3, 13.1), door(14.29, ", other side, back")), "Stone", STONE),
    Wall("x", 21.7, E0, E1, M, (high(11.3, 13.1), door(14.29, ", other side")), "Stone", STONE),
    Wall("y", BATH, 21.7, 24.2, M, (slide(22.42),)),
    Wall("x", 24.2, E0, BATH, M, ()),
    Wall("y", E0, 21.7, EAST2, M, (high(22.3, 23.6), glass(26.42, 3.224)), "Stone", STONE),
    Wall("y", E1, 21.7, EAST2, M, (O(24.8, 27.9, "louvre", 0.25),), "Stone", STONE),
    Wall("x", EAST2, E0, E1, M, (high(11.3, 13.1),), "Stone", STONE),
    # sleeping, on the side of the suites. Two doors, at both ends of the way along the court, make them one apartment
    Wall("y", W0, F1, WEST2, M, (louvre(15.05, 17.25), door(17.80, ", back, other"), high(20.3, 21.3), louvre(23.6, 26.0)), "Stone", STONE),
    Wall(
        "y", W1, F1, WEST2, M, (high(15.2, 16.3), door(17.8, ", other side"), door(23.05, ", other side"), high(24.2, 25.9))
    ),  # the high louvres let air pass through the suites with their doors closed
    Wall("x", 19.5, W0, W1, M, (door(2.72, ", back"),)),  # it opens out: the pan of bath 1 stands near
    Wall("x", 22.0, W0, W1, M, (door(4.86, ", other side, back"),)),
    Wall("y", BATHS, 19.5, 22.0, M, ()),
    Wall("x", WEST2, W0, W1, M, (), "Stone", STONE),
    Wall("x", WEST2, W1, W2, M, (door(MID, ", back"),)),
    Wall("y", W2, F1, 28.0, M, (glass(16.065, 2.17), glass(18.63, 2.41), door(ACROSS, ", back"), glass(23.2, 2.41), glass(25.6, 1.81))),
    # living at the water
    Wall("y", E0, 33.6, BACK, D, (glass(35.005, 2.41), glass(38.015, 2.41)), "Stone", STONE),
    Wall("x", BACK, W2, E0, D, (glass(TO_THE_SEA, 2.684),), "Stone", STONE),
    Wall("y", W0, WEST2, BACK, D, (louvre(26.95, 28.45), door(29.2, ", back"), door(30.45, ", back"), high(32.1, 34.4), louvre(35.8, 38.4)), "Stone", STONE),
    Wall("y", W1, WEST2 + 0.1, 31.6, D, (door(29.2), door(30.45))),
    Wall("x", 29.9, W0, W1, D, ()),
    Wall("x", 31.6, W0, W2, D, (door(MID),)),
    Wall("x", 35.0, W0, W2, D, (door(MID),)),
    Wall("y", W2, 28.0, BACK, D, (slide(30.88),), "Stone", STONE),
    Wall("x", KITCHEN, W2, E0, D, (O(8.35, 10.65, "louvre", 1.09),), "Stone", STONE),
    Wall("y", E0, KITCHEN, 33.6, D, (O(30.75, 33.16, "servery", 0.95, 2.32),), "Stone", STONE),
    Wall("x", 30.2, E0, POWDER, D, (), "Stone", STONE),
    Wall("y", POWDER, EAST2, 30.2, D, (door(29.6, ", back"),), "Stone", STONE),
    Wall("x", BACK, W0, W2, D, (glass(4.3, 3.584),), "Stone", STONE),
    # the upper room: light, clad in boards, held down by rods to the slab
    Wall("x", KITCHEN, W2, E0, U, (door(UP), O(8.34, 8.72, "louvre", 0.65, 2.1), high(9.1, 10.6)), "Boards", LIGHT),
    Wall("y", W2, KITCHEN, 37.9, U, (), "Boards", LIGHT),
    Wall("y", E0, KITCHEN, 37.9, U, (high(29.9, 31.0), high(31.9, 33.3), high(36.2, 37.6)), "Boards", LIGHT),
    Wall("x", 31.5, HALL, E0, U, ()),
    Wall("y", HALL, KITCHEN, 31.5, U, (door(30.92, ", other side, back"),)),
    Wall("x", 37.9, W2, E0, U, (glass(TO_THE_SEA, 2.684),), "Boards", LIGHT),
    # added after the first visit. They stand at the end of the list, so that the numbers of the walls above stay what others know them by
    Wall("y", 5.42, 31.6, 35.0, D, (slide(33.4),)),  # a way of its own to the bed of the parents, beside their bath
    Wall("x", EAST2, E0, E1, D, (), "Stone", STONE, M - 0.02),  # under the wall of the grandparents
    Wall("y", E0, EAST2, KITCHEN, D, (), "Stone", STONE, D + 2.55),  # the small room at the dining place is closed towards the court
    Wall("x", 30.2, POWDER, E1, D, (door(14.3),), "Stone", STONE, D + 2.55),  # its lobby, entered from the dining place
    Wall("y", E1, EAST2, 30.2, D, (), "Stone", STONE, D + 2.55),
]
POSTS = [(E2 - 0.1, y) for y in (8.6, RAMPS[0], 14.0, 17.0, RAMPS[1], RAMPS[2], 25.0, 28.5, 30.3, 33.6, 36.4, 39.3)] + [
    (7.7, 8.5),
    (2 * ARRIVE - SIDE, 8.5),
    (E0, 39.32),
    (W2, 39.32),
]
eave_at = lambda x, y: EAVES[A] if y < F1 else EAVES[M] if y < (WEST2 if x < 8 else 29.0) else EAVES[D]


def room_at(x, y, z):
    """The room in which this point lies, or None for the open air"""
    for name, (x0, x1, y0, y1, floor) in ROOMS.items():
        if name not in OUTDOOR_ROOMS and x0 < x < x1 and y0 < y < y1 and abs(floor - z) < 1.0:
            return name
    return None


def sides(w, s):
    """The rooms on both sides of a wall at s along it: (towards the street or left, towards the sea or stream)"""
    at = (lambda off: (s, off, w.floor)) if w.way == "x" else (lambda off: (off, s, w.floor))
    return room_at(*at(w.lo - 0.16)), room_at(*at(w.lo + w.t + 0.16))


def inward(w, s):
    """+1 or -1: the direction across an outer wall that leads indoors, at s along it. 0: indoors on both sides, or on neither"""
    low, high = sides(w, s)
    return 0 if bool(low) == bool(high) else 1 if high else -1


# ---- roofs: hipped, all with the same slope
@dataclasses.dataclass(frozen=True)
class Roof:
    rect: tuple  # x0, x1, y0, y1 of the whole hipped roof, of which one may see only a part
    eave: float
    walls: tuple  # the walls below. A lower roof goes on under this one as far as they stand
    clip: tuple = (-9, 99, -9, 99)


GUTTER = 1.52  # nearer to the boundary than 1.5 m needs the council
# Beside the stair to the upper room the two roofs keep their planes and end short of it, so that the gutter hangs before the fascia as
# everywhere and passes the frame of the stair roof (x 7.24) and its balustrade: the sheet ends here and reaches 50 mm into the gutter
STAIR_EAVE = 7.12
TIMBER_TO = {name: STAIR_EAVE - 0.051 for name in ("suites", "second_kitchen")}  # the outer face of their fascia; rafters and lining behind it
ROOFS = dict(
    front=Roof((GUTTER, 16.95, 7.5, 15.8), EAVES[A], (W0, E2, FRONT, F1)),
    suites=Roof((GUTTER, 7.22, 9.0, 27.5), EAVES[M], (W0, W2, F1, WEST2), (-9, STAIR_EAVE, -9, 99)),
    grandparents=Roof((10.35, 16.95, 9.0, 29.5), EAVES[M], (E0, E1, F1, EAST2)),
    second_kitchen=Roof((GUTTER, 7.22, 21.0, 40.3), EAVES[D], (W0, W2, WEST2, KITCHEN), (-9, STAIR_EAVE, -9, KITCHEN)),
    # these two lean against the upper room, so that no rain runs to its walls
    parents=Roof((GUTTER, 11.72, 20.0, 40.3), EAVES[D], (W0, W2, KITCHEN, BACK), (-9, W2 - T / 2, KITCHEN, 99)),
    water=Roof((4.95, 16.95, 29.3, 40.3), EAVES[D], (E0, E2, DINING, BACK), (E0 + T / 2, 99, -9, 99)),
    upper=Roof((5.95, 11.62, 28.1, 40.1), EAVES[U], (W2, E0, KITCHEN, BACK)),
)
GATE = (*about(ARRIVE, 2.0), 0.5, 2.5)  # the small roof over the gate


def roof_under(x, y, floor):
    """The plane of the roof above this place, seen from a room on this floor: the roof of its own terrace, or else the highest one. None: open sky"""
    got = [
        (r.eave, r.eave + SLOPE * min(x - r.rect[0], r.rect[1] - x, y - r.rect[2], r.rect[3] - y))
        for r in ROOFS.values()
        if max(r.rect[0], r.clip[0]) <= x <= min(r.rect[1], r.clip[1]) and max(r.rect[2], r.clip[2]) <= y <= min(r.rect[3], r.clip[3])
    ]
    own = [z for eave, z in got if eave == EAVES[floor]]
    return max(own or [z for _, z in got], default=None)


def seat(w, s, floor=None):
    """The highest a wall may reach at s along it: under the rafters, at whichever face of it is lower. None: no roof lies on it"""
    got = [roof_under(*((s, q) if w.way == "x" else (q, s)), w.floor if floor is None else floor) for q in (w.lo, w.lo + w.t)]
    got = [z - RAFTER_SEAT for z in got if z is not None]
    return min(got, default=None)


CARS = (1.9, 7.6, 0.95, 6.0)
PORCH = (GUTTER, 12.75, 6.0, 8.38, 2.40, 0.03)  # a low roof before the house, from where the rules allow a roof: x, x, y, y, height in front, slope
YARD = (1.9, 4.45, 7.55, 6.40)  # room for the machines from, to; drying place to; its screen towards the cars
POOL_EDGE = 0.95  # the glass around the swimming pool, on the side of the neighbour
TABLE = ((E0 + E2) / 2, 35.0)  # the long table stands in the middle of the dining place

# ---- water: (y0, y1, level). The last one is the large pond
FALLS = (0.28, 0.55, 0.20, 0.55, 0.25, 0.45)  # one hears two of them; between them the water lies still
POOLS = [
    (a, b, round(-0.12 - sum(FALLS[:k]), 2))
    for k, (a, b) in enumerate(((3.2, 7.5), (7.5, 13.3), (13.3, 17.3), (17.3, 24.1), (24.1, 28.0), (28.0, 34.2), (34.2, 46.2)))
]
# no deeper than the fish and the lilies need: the state of Queensland advises 0.6 to 0.7 m at most for a pond in a garden, keepers of rainbowfish
# 0.45 to 0.60, "greater depths are not necessary". The owner felt that 1.30 m was too deep
DEEP_STREAM, DEEP_POND = 0.45, 0.70
SPILL = 0.76  # width of each fall: narrow, between stones
SWIM = (2.0, 10.8, 43.9, 47.4)  # the swimming pool. At its end by the pond there is room to lie in the shade, and to pass between that and the water
SHADE = (12.25, 45.0, 2.5)  # the umbrella at the pool: its pole, and how wide it is
LOUNGERS = (11.73, 12.78)  # their middles, one on each side of the pole; heads to the home, feet to the sea, and the water beside them
SWIM_LEVEL, SWIM_DEEP = GARDEN - 0.08, 1.35
# ---- the glass around the swimming pool and its gates. The stream and the pond are open: the home is what holds a small child
WATER_X, GLASS_Y, TURN_X = E2 - 0.08, 42.9, 13.4
GATES = {"pool": about(TO_THE_SEA, 0.95), "pool by the pond": (46.40, 47.35)}  # the second is where the path arrives: along y, at TURN_X
FENCE_HIGH = 1.20
# the stair to the upper room, straight up in the court beside the way: x, x, where it begins, treads, going
STAIR = (*about(UP, 1.0), 24.48, 14, 0.28)
CHAMBER = (TURN_X, 16.35, 39.50, 41.90)  # pump and filter of the stream, under the terrace
RETURN = [(15.6, 41.0), (16.75, 40.2), (16.75, 34.0), (19.35, 33.6), (19.35, 3.0), (17.9, 3.0)]  # the pipe that brings the water back to the spring
STEPS = (*about(TO_THE_SEA, 3.6), 40.7, 5)  # from the terrace to the garden: x, x, y, how many. As wide as the glass of the living room; the rest is planted
STEPS_GO = 0.30
STEPS_END = STEPS[2] + STEPS_GO * (STEPS[3] - 1)
PANELS = {1.57: 2, 1.81: 2, 2.17: 2, 2.41: 2, 2.684: 3, 3.224: 3, 3.584: 3, 3.118: 4, 3.598: 4, 5.344: 6}  # glass doors of the shops: width, leaves
PANES = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.3)  # pool glass of the shops, 1200 high and 12 thick
# the machines of the swimming pool, in a low box along the garden wall on the stream side, doors to the lawn: nobody sees it before the sea
POOL_MACHINES = (19.05, 19.75, 46.9, 48.9)  # x, x, y, y
EDGE = 49.1  # the low wall in which the garden ends
# where each thing in the kitchens and the laundry has its middle: x, y. Cupboards, pipes and cables all read it here
SPOTS = {
    "Sink of the kitchen": (9.16, 29.97),
    "Dishwasher of the kitchen": (9.91, 29.97),
    "Hob of the kitchen": (7.60, 30.02),
    "Bins of the kitchen": (8.38, 29.97),
    "Fridge of the kitchen": (7.03, 31.795),
    "Oven of the kitchen": (7.03, 32.47),
    "Hob of the second kitchen": (3.45, 27.01),  # on the wall to the street, away from the window
    "Sink of the second kitchen": (2.41, 27.61),  # below the window
    "Dishwasher of the second kitchen": (2.41, 28.21),
    "Fridge of the second kitchen": (4.66, 27.13),
    "Laundry tub": (3.21, 8.87),
    "Washing machine": (4.11, 8.87),
    "Dryer": (4.71, 8.87),  # a heat pump dryer beside the washer: in the wet season nothing dries outside
    "Sink of the cooking place outside": (12.70, 30.61),
    "Grill of the cooking place outside": (12.70, 31.36),  # at the outer end, away from the wall
}
# where a wall stands so close behind an eave that no gutter fits: roof, from x to x along its eave towards the sea, how far to the wall. A saddle
# carries the rain over the slot and down to the gutter round the corner: nothing in it to clear
SADDLES = (("grandparents", 10.35, 11.035, 0.03),)
SPINDLES = ((14.45, 40.60), (14.62, 40.85))  # x, y: the valves of the two bottom drains are turned from the deck, under a small lid each
TANK_HATCH = (4.14, 4.76, 2.30, 2.92)  # x, x, y, y: between the two cars, so that one gets to the pump of the rain tank without moving them
STEP_OUT, TO_PORCH = (
    0.95,
    (1.70, 4.50),
)  # paving beside the second car: one gets out of it with dry feet; and wider from this y on, where one walks past the post to the porch
SEA_BEDS = (
    (W0 - STONE / 2, STEPS[0]),
    (STEPS[1], CHAMBER[0]),
)  # beds between the terrace and the garden, on both sides of the steps; the right one runs to the room of the pond, so that there is ground under every step
SEAT, SEAT_DEEP, BED_SOIL = 0.45, 0.30, 0.38  # the wall before them is as high as a seat, and looks at the water
STRIP = 0.80  # the bed along the neighbour, outside the glass of the pool


def centre(y):
    """The middle of the stream. It swings, as water does"""
    return 18.12 + 0.30 * math.sin(y / 2.3 + 0.6) + 0.13 * math.sin(y / 0.9)


def smooth(pts, times=3):
    """A soft line through the neighbourhood of these points"""
    for _ in range(times):
        pts = [
            q
            for (a, b), (c, d) in zip(pts, pts[1:] + pts[:1])
            for q in ((0.75 * a + 0.25 * c, 0.75 * b + 0.25 * d), (0.25 * a + 0.75 * c, 0.25 * b + 0.75 * d))
        ]
    return pts


BANKS = 16.92, 19.32  # between the home and the hedge


def pool_shape(y0, y1):
    """The outline of one pool: narrow at its falls, wide between them, and never the same on both sides"""
    room = box(BANKS[0], y0, BANKS[1], y1)
    if y1 > 40:  # the large pond, with a bay to the terrace and one to the garden
        c = centre(34.2)
        neck = [(c - SPILL / 2, 34.0), (c + SPILL / 2, 34.0), (c + SPILL / 2, 34.5)]
        pts = [
            (19.0, 35.5),
            (19.3, 37.4),
            (18.75, 39.0),
            (19.2, 40.8),
            (19.35, 43.0),
            (18.7, 44.9),
            (17.5, 45.6),
            (16.8, 46.5),
            (15.3, 46.3),
            (14.25, 45.2),
            (14.35, 43.9),
            (15.3, 43.3),
            (15.7, 42.3),
            (16.75, 41.6),
            (17.05, 40.0),
            (16.95, 38.4),
            (17.25, 36.9),
            (17.0, 35.6),
        ]
        shape = Polygon(smooth(pts)).union(Polygon([*neck, (18.4, 35.8), (17.2, 35.8), (c - SPILL / 2, 34.5)]))
        return shape.buffer(0.25).buffer(-0.25).intersection(box(0, y0, 19.38, y1 + 1)).simplify(0.01)
    k, n = round(y0 * 10), 25
    left, right = 0.76 + 0.36 * math.sin(k * 1.3), 0.76 + 0.36 * math.sin(k * 2.1 + 1)
    left = min(left, min(centre(y0 + (y1 - y0) * i / 24) for i in range(25)) - SPILL / 2 - BANKS[0] - 0.04)  # it never runs along the edge as a straight line
    lean, tilt = 0.42 * math.sin(k * 0.7), 0.42 * math.cos(k * 1.1)  # where along the pool each side is widest
    swell = lambda s, q: math.sin(math.pi * min(1, max(0, s + q * s * (1 - s) * 2))) ** 0.75
    ys = [y0 + (y1 - y0) * i / (n - 1) for i in range(n)]
    s = [i / (n - 1) for i in range(n)]
    pts = [(centre(y) - SPILL / 2 - left * swell(q, lean), y) for y, q in zip(ys, s)] + [
        (centre(y) + SPILL / 2 + right * swell(q, tilt), y) for y, q in reversed(list(zip(ys, s)))
    ]
    return Polygon(pts).buffer(0).intersection(room).simplify(0.008)


def stream(y0, y1):
    """The outline of one pool as it lies: drawn back where the path runs"""
    shape = (
        pool_shape(y0, y1).difference(trail().buffer(0.12)).difference(box(E2 - 1.2, 39.8, 17.0, 42.5))
    )  # and at the corner of the terrace, where its bank needs the room
    return max(getattr(shape, "geoms", [shape]), key=lambda g: g.area)


def bank_bed():
    """The bed between the dining place and the pond, round the corner of the terrace"""
    along = box(E2, 34.2, E2 + BANK_WIDE, CHAMBER[3] + BANK_WIDE).union(box(15.3, CHAMBER[3], E2, CHAMBER[3] + BANK_WIDE))
    return along.difference(stream(*POOLS[-1][:2]).buffer(0.10))


def trail_beds():
    """The soil beside the path: along the garden wall, 0.25 to 0.55 m wide because the path swings, and by the pond to the stones of the bank. Low
    plants grow there, and higher ones where it is widest, so that one walks between green and water and not along a bare wall"""
    line = [p for p in TRAIL if 21.0 <= p[1] <= 46.0]
    to_wall = Polygon([*line, (WIDE - 0.15, line[-1][1]), (WIDE - 0.15, line[0][1])])
    water = unary_union([stream(y0, y1).buffer(0.10) for y0, y1, _ in POOLS])
    return unary_union([to_wall, box(18.0, 32.0, 19.3, 37.0)]).difference(trail()).difference(water)


def depths(k):
    """How the bottom goes down from the bank of a pool: (how far from the bank, how deep)"""
    # first a shelf of 0.3 m, nowhere deeper than 0.12: who steps in stands, and climbs out. From there it goes down gently, so that one sees a
    # floor of pebbles and no pit; the deepest part is only where the water is wide, away from the path
    pond = (0, 0.12), (0.30, 0.24), (0.50, 0.38), (0.70, 0.54), (0.90, DEEP_POND)
    return pond if k == len(POOLS) - 1 else ((0, 0.12), (0.28, 0.23), (0.42, 0.34), (0.54, DEEP_STREAM))


def volume(k):
    shape, steps = stream(*POOLS[k][:2]), depths(k)
    areas = [shape.buffer(-inset).area for inset, _ in steps] + [0]
    return sum((a - b) * down for (_, down), a, b in zip(steps, areas, areas[1:]))


# ---- the garden path: from the bridge along the far bank to the pond and out on the lawn, so that nobody turns back. Single flat stones in gravel
# between plants, one walks behind the other. The bank above the bridge stays wild: entrance and reception look at it. Where the stream or the pond
# took the whole bank, the edge of the water draws back under the path
TRAIL_WIDE = 0.7
TRAIL = [  # its middle, from the bridge down: never straight for long, along the wall where the pond is wide and beside the water where the bank is
    (19.20, 20.85), (19.14, 22.0), (18.96, 23.2), (19.22, 24.6), (18.98, 26.0), (18.98, 27.6), (19.16, 29.0), (19.05, 30.6), (19.20, 32.6),
    (19.20, 34.3), (18.96, 35.8), (19.20, 37.4), (18.94, 39.2), (19.20, 41.2), (19.08, 43.0), (18.86, 44.6), (18.15, 46.2), (16.9, 47.3),
    (15.4, 47.7), (14.0, 47.3), (13.5, 46.6),
]  # fmt: skip
TRAIL_RISE = 0.18  # the walking surface, above the water of the pool beside it
# the flights: (where it begins along y, where it ends, how many risers). Between them it is level, a hand above the pool beside it
TRAIL_STEPS = ((21.9, 23.1, 3), (24.1, 25.7, 4), (28.0, 28.8, 2), (34.2, 35.4, 3))  # goings of 0.4: wide enough for a whole shoe and a stick
TRAIL_LEVELS = [M, *(round(POOLS[k][2] + TRAIL_RISE, 2) for k in (3, 4, 5, 6))]  # before the first flight it is the deck of the bridge
TRAIL_SEAT = (26.2, 27.5)  # where one stays: back to the wall, the fall at 28.0 to hear and the pond to see


def trail():
    """The trail as a shape in plan"""
    return LineString(TRAIL).buffer(TRAIL_WIDE / 2, cap_style="flat", join_style="round")


def trail_treads():
    """(from y, to y, height of the walking surface) along the trail, treads and level stretches alike"""
    out, at = [], TRAIL[0][1] - TRAIL_WIDE
    for (a, b, n), high, low in zip(TRAIL_STEPS, TRAIL_LEVELS, TRAIL_LEVELS[1:]):
        rise, going = (high - low) / n, (b - a) / n
        out.append((at, a, high))
        out += [(a + going * k, a + going * (k + 1), round(high - rise * (k + 1), 3)) for k in range(n - 1)]
        at = b - going
        out.append((at, b, low))
        out[-1], at = (at, b, low), b
    out.append((at, 50.0, TRAIL_LEVELS[-1]))
    return out


# the skimmer of the pond, its middle: in the water's edge at the corner of the terrace
SKIMMER = (16.60, 41.25)  # in the bank: its lid is reached from the deck, and its mouth is at the edge of the water at x 17.0
# what is left free for it: (x, y, x, y), from, to. Above the water the wall of the bed and the bank go on unbroken
SKIMMER_NICHE = (((16.45, 41.08, 16.76, 41.42), -2.66, -1.75), ((16.76, 41.08, 17.00, 41.42), -2.66, -2.37))
# where water has to get through and no stone may lie: the mouth of the spring, the screen before the refuge, the skimmer and the overflow
NO_STONE = (
    box(18.2, 2.95, 18.6, 3.2),
    box(18.35, 6.5, 19.1, 6.7),
    box(16.45, 41.05, 17.28, 41.50),  # the skimmer: nothing lies on its lid or before its mouth
    box(14.95, 46.0, 16.3, 46.65),
)


def boulders():
    """Stones along the water: (x, y, foot, size, turn, kind). Large ones stand at the falls and in the bends, half in the water; smaller ones close the bank."""
    r = random.Random(11)
    out, free = (
        [],
        unary_union([box(E2, CROSS[0] + 0.1, 19.7, CROSS[1] - 0.1), box(SIDE, 4.0, 17.2, 5.5), box(13.4, 44.1, 14.1, 44.8), trail()]),
    )  # the bridge, the trail, and the places where one steps to the water
    walls = box(E2 + 0.05, FRONT, 19.75, 48.9).union(box(TURN_X + 0.95, STEPS[2] + 0.3, 19.75, 48.9)).union(box(SIDE + 0.3, 2.4, 19.75, FRONT))

    def lay(x, y, z, size, turn):
        spot = Point(x, y).buffer(size * 0.42)
        if walls.contains(spot) and not spot.intersects(free) and all(math.hypot(x - a, y - b) > 0.31 * (size + s) for a, b, _, s, *_ in out):
            out.append((x, y, z, size, turn, r.randrange(6)))

    for k, (y0, y1, level) in enumerate(POOLS):
        if k + 1 < len(POOLS):  # two or three large ones hold each fall
            c = centre(y1)
            for side_, far in ((-1, 0.42), (1, 0.42)):
                size = r.uniform(0.95, 1.25)
                lay(c + side_ * (SPILL / 2 + far * size), y1 + r.uniform(0.0, 0.25), level - 0.24 * size, size, r.uniform(0, 6.28))
            lay(c + r.choice((-1, 1)) * (SPILL / 2 + 0.75), y1 + 0.8, level - 0.55, r.uniform(0.6, 0.8), r.uniform(0, 6.28))
    for k, (y0, y1, level) in enumerate(POOLS):
        line = stream(y0, y1).exterior
        s = 0.0
        while s < line.length:
            p, q = line.interpolate(s), line.interpolate(s + 0.05)
            size = r.choice((0.50, 0.62, 0.75, 0.90, 1.05, 1.25) if k == len(POOLS) - 1 else (0.38, 0.48, 0.58, 0.70, 0.85))
            if not (k and p.y < y0 + 0.05) and not (k + 1 < len(POOLS) and p.y > y1 - 0.05):
                along = math.atan2(q.y - p.y, q.x - p.x)
                out_ = r.uniform(-0.12, 0.16)  # some stand in the water, some on the bank
                lay(p.x + out_ * math.sin(along), p.y - out_ * math.cos(along), level - 0.22 * size, size, along + r.uniform(-0.5, 0.5))
            s += size * r.uniform(0.45, 0.80)
    for k, (y0, y1, level) in enumerate(POOLS):  # smaller ones close every gap that is left, so that no rim is seen
        line = stream(y0, y1).exterior
        for s in [0.12 * i for i in range(int(line.length / 0.12))]:
            p, q = line.interpolate(s), line.interpolate(s + 0.05)
            at_fall = (k and p.y < y0 + 0.05) or (k + 1 < len(POOLS) and p.y > y1 - 0.05)
            if not at_fall and all(math.hypot(p.x - a, p.y - b) > 0.40 * size + 0.10 for a, b, _, size, *_ in out):
                size, turn = r.uniform(0.34, 0.50), math.atan2(q.y - p.y, q.x - p.x) + r.uniform(-0.4, 0.4)
                if walls.contains(Point(p.x, p.y).buffer(0.1)) and not free.contains(Point(p.x, p.y)):
                    out.append((p.x, p.y, level - 0.24 * size, size, turn, r.randrange(6)))
    c = centre(3.2)
    for x, y, size in ((c - 0.45, 3.0, 1.0), (c + 0.5, 2.95, 0.9), (c + 0.05, 2.75, 1.1)):  # the spring comes out between three of them
        lay(x, y, -0.22, size, x)
    # a second row, higher, holds the bed at the dining place: with those at the water it is a bank of rock and leaves, and no wall
    y = 34.5
    while y < CHAMBER[3] + 0.3:
        size = r.uniform(0.62, 0.86)
        out.append((E2 + BANK_WIDE + 0.17 + r.uniform(-0.03, 0.05), y, BANK_BED - 0.52 * size, size, math.pi / 2 + r.uniform(-0.25, 0.25), r.randrange(6)))
        y += size * r.uniform(0.78, 0.95)
    x = E2 + BANK_WIDE + 0.05  # and round the corner to the terrace, from the ground up: no cut soil is seen from the lawn or the pool
    while x > 15.35:
        size = r.uniform(0.84, 0.95)
        out.append((x, CHAMBER[3] + BANK_WIDE + 0.14, GARDEN - 0.05, size, r.uniform(-0.2, 0.2), r.randrange(6)))
        x -= size * r.uniform(0.62, 0.72)
    clear, way = unary_union([*NO_STONE, trail()]), trail()
    out = [q for q in out if not Point(q[0], q[1]).buffer(q[3] * 0.54).intersects(clear)]  # a stone reaches this far from its middle
    for y0, y1, level in POOLS[3:]:  # small ones where the path runs beside the water, with gaps for rushes: no straight rim
        line, s = stream(y0, y1).exterior, 0.0
        while s < line.length:
            p, size = line.interpolate(s), r.uniform(0.20, 0.31)
            far = way.distance(p)
            if 0.05 < far < 0.2 and max(y0 + 0.3, CROSS[1] + 0.35) < p.y < y1 - 0.2 and r.random() < 0.93:
                at = way.exterior.interpolate(way.exterior.project(p))
                k = (0.52 * size + 0.01) / far  # so far from the path that nothing reaches into it
                x, y = at.x + (p.x - at.x) * k, at.y + (p.y - at.y) * k
                if all(math.hypot(x - a, y - b) > 0.42 * (size + c) for a, b, _z, c, *_ in out) and not any(
                    n.distance(Point(x, y)) < size / 2 for n in NO_STONE
                ):
                    out.append((x, y, level - 0.36 * size, size, r.uniform(0, 6.28), r.randrange(6)))
            s += size * r.uniform(0.8, 1.3)
    return out


COOLERS = [
    (9.0, 1.30),
    (10.25, 1.30),
]  # outdoor units, behind the wall to the street in the front garden, blowing to the garden: away from the sea, the beds and the way in
