"""Where solids share space, and why they may. Exceptions are listed here, and nowhere else."""

import collections
import dataclasses

import numpy as np
from layers import ANY_WALL, FACADE, FIT, LAND, SKING, STAIR, WEQ, numbers
from measure import shared, to_line

from .view import AFTER, TODAY, bare

SLEEVE = "sleeve"
CLEARLY = 2e-7  # cubic metres that two solids must share to count
BURIED = numbers(WEQ, SKING)
TURNED_OVER = numbers(FIT, STAIR) + TODAY.gone + AFTER.gone  # layers in which the right unit differs from the left


@dataclasses.dataclass(frozen=True)
class Meeting:
    """A pipe may go into something for a reason. Every part that is given has to fit."""

    reason: str
    families: tuple = ()
    systems: tuple = ()
    starts: tuple = ()
    exactly: tuple = ()
    holds: str = ""
    of_pipe: str = ""
    layers: tuple = ()
    but: tuple = ()

    def fits(self, pipes, pipe, other):
        name = other.name
        return (
            (not self.families or pipes.family(pipe) in self.families)
            and (not self.systems or pipes.run(pipe)["sys"] in self.systems)
            and (not (self.starts or self.exactly) or name.startswith(self.starts or ("\0",)) or bare(name) in self.exactly)
            and self.holds in name
            and self.of_pipe in pipe.name
            and (not self.layers or other.layer in self.layers)
            and not any(word in name for word in self.but)
        )


MEETINGS = (
    Meeting(
        "chased in",
        families=("cold",),
        starts=("Wall, stair to bath", "Upper wall, bath to hallway"),
        exactly=("Upper floor finish", "Back wall", "Floor slab", "Infill of the future back door"),
    ),
    Meeting("chased in", families=("cold", "ac", "duct", "air"), layers=ANY_WALL, but=("eam", "olumn")),
    Meeting("connection", families=("air",), starts=("Range hood", "EF", "Hood")),
    Meeting("outlet", families=("storm",), holds="balcony channel"),
    Meeting("connection", systems=("spout",), starts=("Water tank", "Yard paving")),
    Meeting("connection", families=("cold",), starts=("WH", "Water meter", "Water tank", "Booster pump")),
    Meeting("connection", families=("ac",), starts=("AC",)),
    Meeting("connection", families=("duct",), starts=("NET", "MDP", "KWH", "EV ")),
    Meeting("connection", systems=("soil", "waste"), starts=("Toilet", "Upper toilet", "Floor drain", "Washing machine")),
    Meeting("spout mouth", systems=("spout",), holds="balcony finish"),
    Meeting("inside the cabinet", starts=("Kitchen cabinets", "Kitchen worktop"), of_pipe="bak dapur"),
    Meeting("connection", families=("soil",), starts=("Septic",)),
    Meeting("sealed collar", systems=("cond", "ac"), holds="balcony finish"),
    Meeting("connection", starts=("Jet washer", "Grease trap", "Rodding cover")),
    Meeting("outlet", families=("storm",), starts=("Gutter", "Yard channel")),
)
ONE_BODY = {"Car ": "car", "Stair handrail": "welded"}


def on_ground(solid):
    return solid.layer in numbers(LAND)


class Contacts:
    """Every pair of solids that share space, found once and asked about for both states of the house."""

    def __init__(self, house):
        self.house, self.pipes = house, house.pipes
        self.lo = np.array([s.lo for s in house])
        self.hi = np.array([s.hi for s in house])
        self.mirrored = [s.group.startswith(house.right.name) and s.layer not in TURNED_OVER for s in house]
        self.pairs = {}

    def near(self, i, others, by):
        """Those of `others` whose box comes within `by` of the box of i."""
        return others[((self.lo[others] < self.hi[i] + by) & (self.hi[others] > self.lo[i] - by)).all(1)]

    def reason(self, a, b):
        """Why two solids may share space, or None."""
        for x, y in ((a, b), (b, a)):
            if self._ends_in_drain(x, y):
                return "into the drain"
        for x, y in ((a, b), (b, a)):
            for start, reason in ONE_BODY.items():
                if x.name.startswith(start) and y.name.startswith(start):
                    return reason
            if self.pipes.is_one(x):
                return self._pipe_meets(x, y)
            if on_ground(y) and (x.layer in BURIED or x.name.startswith("Yard wall column")):
                return "buried"
        return None

    def _ends_in_drain(self, x, y):
        if not (self.pipes.is_one(x) and self.pipes.is_one(y) and x.group == y.group):
            return False
        a, b = self.pipes.run(x), self.pipes.run(y)
        return a["sys"] == "cond" and b["sys"] == "storm" and to_line(a["pts"][-1], b["pts"]) < 0.05

    def _pipe_meets(self, pipe, other):
        if self.pipes.is_one(other) and pipe.group == other.group:
            a, b = self.pipes.run(pipe)["name"], self.pipes.run(other)["name"]
            return "bend" if a == b else "junction" if frozenset((a, b)) in self.pipes.joined else None
        if on_ground(other):
            return "in the ground or floor"
        if other.name.startswith("Tie beam"):
            return SLEEVE if pipe.hi[2] < 0.05 else None
        return next((m.reason for m in MEETINGS if m.fits(self.pipes, pipe, other)), None)

    def _look(self, i, j):
        """(reason, bounds and volume of what the two share), or None when they share nothing."""
        if (i, j) not in self.pairs:
            a, b = self.house.solids[i], self.house.solids[j]
            both = shared(a.mesh, b.mesh, CLEARLY)
            self.pairs[i, j] = None if both is None else (self.reason(a, b), both.bounds, both.volume)
        return self.pairs[i, j]

    def among(self, there):
        """[(solid, solid, reason, bounds, volume)] for the solids with these numbers. A pair that is only the mirror image of one in the left
        unit is not looked at twice."""
        there, out = np.array(there), []
        for at, i in enumerate(there):
            for j in self.near(i, there[at + 1 :], -6e-4):
                if not (self.mirrored[i] and self.mirrored[j]) and (found := self._look(i, j)):
                    out.append((self.house.solids[i], self.house.solids[j], *found))
        return out

    def loose(self, there):
        """Groups of solids that touch each other and not the rest of the house."""
        there = np.array(there)
        parent = {i: i for i in there}

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        for at, i in enumerate(there):
            for j in self.near(i, there[at + 1 :], 1.2e-3):
                parent[root(i)] = root(j)
        groups = collections.defaultdict(list)
        for i in there:
            groups[root(i)].append(self.house.solids[i].name)
        house = max(groups.values(), key=len)
        return [names for names in groups.values() if names is not house]


def base_building(house):
    return [i for i in house.then(TODAY) if house.solids[i].layer not in FACADE]
