"""A person gets into every room, gets by, and gets out again."""

import doors
from checking import Seen, check
from layers import DECK, FIT, FRAME, FSTAIR, FURN, POWER, STAIR, SWS, UFIT, UFURN, WEQ, numbers
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from .view import AFTER, STATES, TODAY

BODY, ROUTE = 0.60, 0.80  # metres: how wide a person is, and the way from the front door for trays and prams
STANDS = numbers(FIT, UFIT, STAIR, FURN, UFURN, FRAME, WEQ, SWS, POWER)
KITCHEN_LATER = numbers(DECK, FSTAIR)
TV_ROOM = "R. TV (kanan)"
OPEN_SIDE = {TV_ROOM: box(2.98, 9.1, 5.74, 9.95)}  # no wall and no door: you walk in from the hall
HALL = unary_union([box(2.95, 5.15, 5.775, 12.35), box(6.225, 5.15, 9.05, 12.35), box(5.70, 5.61, 6.30, 8.08)])  # both halves, in the world
FRONT_DOOR = Point(3.6, 5.6)
GOALS = {
    "stair": (3.4, 6.7),
    "front room": (3.4, 5.75),
    "left bathroom": (3.4, 9.3),
    "dining and kitchen": (3.4, 10.6),
    "left glass doors": (4.4, 11.9),
    "right bedroom": (8.6, 5.75),
    "store": (8.6, 7.65),
    "right bathroom": (8.6, 9.3),
    "TV room": (7.6, 11.0),
    "right glass doors": (7.6, 11.9),
}


def is_bathroom(name):
    return "mandi" in name


def pieces(shape):
    return [p for p in getattr(shape, "geoms", [shape]) if not p.is_empty]


def doorway(door, room):
    """The opening with 0.7 m of floor outside the room, or None when the door leads elsewhere."""
    a, b = door["o"][0] + doors.FR, door["o"][1] - doors.FR
    w0, w1 = door["w"]
    for low, high in ((w0 - 0.02, w1 + 0.7), (w0 - 0.7, w1 + 0.02)):
        way = box(low, a, high, b) if door["ax"] == 0 else box(a, low, b, high)
        if way.intersection(room).area < 0.2:
            return way if way.buffer(0.03).intersects(room) else None
    return None


class Room:
    """What a person meets in a room: its floor, what stands on it, and how far a body gets from the doorway."""

    def __init__(self, house, name, state):
        letter, self.z, floor, self.places = house.rooms[name]
        self.unit = next(u for u in house.units if u.letter == letter)
        self.floor = unary_union([box(x0, y0, x1, y1) for x0, x1, y0, y1 in floor])
        self.free = self.floor.difference(unary_union([self.unit.plan(s) for s in self.unit if self._stands(s, state)]))
        self.gates, self.leaves = [OPEN_SIDE[name]] if name in OPEN_SIDE else [], []
        for door in house.doors:
            hangs = self.unit.uses(door, state)
            if abs(door["z"] - self.z) > 0.1 or not (hangs or door["name"] == "Front bedroom door"):  # its opening is there without a door
                continue
            if way := doorway(door, self.floor):
                self.gates.append(way)
                if hangs:
                    self.leaves.append(doors.leaf_open(door))

    def _stands(self, s, state):
        if s.layer in state.gone or s.name.startswith("Kitchen cabinets") or s.name == "Upper slab":
            return False
        if s.layer in KITCHEN_LATER:
            return s.name.startswith(("Tall", "Kitchen worktop"))
        return s.layer in STANDS and s.lo[2] < self.z + 1.9 and s.hi[2] > self.z + 0.06

    def reached(self, door_shut=False):
        """The part of the room that a body gets to from the doorway."""
        way = self.free.union(unary_union(self.gates)).buffer(0.001)
        if not door_shut:
            way = way.difference(unary_union(self.leaves))
        half = BODY / 2 - 0.001
        inside = [p for p in pieces(way.buffer(-half)) if any(p.distance(g.centroid) < 0.15 for g in self.gates)]
        return unary_union(inside).buffer(half) if inside else Polygon()

    def missed(self, door_shut=False):
        there = self.reached(door_shut)
        return [p for p in self.places if there.is_empty or there.distance(Point(p)) > 0.12]

    @property
    def area_reached(self):
        return self.reached().intersection(self.free).area


@check("every room can be entered and used with its door open", serves=["doors-and-rooms"])
def rooms_usable(house):
    for state in STATES:
        for name in house.rooms:
            if name == TV_ROOM and state is AFTER:
                continue  # a kitchen by then
            room = Room(house, name, state)
            share = room.area_reached / max(room.free.area, 0.01)
            if state is TODAY:
                yield Seen(f"{name} {room.floor.area:.2f} m2, {share:.0%} of its free floor reached")
            if is_bathroom(name):  # step in, turn with the door open, then shut it and use the room
                if room.area_reached < 0.36:
                    yield f"{name}, {state.name}: no place to stand clear of the door and shut it"
                elif missed := room.missed(door_shut=True):
                    yield f"{name}, {state.name}: a person {BODY:.2f} m wide cannot reach {missed}"
            elif (missed := room.missed()) or share < 0.3:
                yield f"{name}, {state.name}: a person {BODY:.2f} m wide cannot reach {missed}"


@check("a wide route leads from the front door to every part of the ground floor", serves=["one-reception", "doors-and-rooms"])
def wide_route(house):
    yield Seen(f"{ROUTE:.2f} m to {', '.join(GOALS)}")
    stands = [
        house.left.plan(s) if s.name.startswith("L sofa") else box(*s.lo[:2], *s.hi[:2])
        for s in house.on(*numbers(FIT, STAIR, FURN, FRAME))
        if s.lo[2] < 2.0 and s.hi[2] > 0.26 and not s.name.startswith("Kitchen cabinets")
    ]
    half = ROUTE / 2 - 0.001
    way = min(pieces(HALL.difference(unary_union(stands)).buffer(-half)), key=lambda p: p.distance(FRONT_DOOR)).buffer(half)
    yield from (f"{name}: {way.distance(Point(at)):.2f} m short" for name, at in GOALS.items() if way.distance(Point(at)) > 0.05)
