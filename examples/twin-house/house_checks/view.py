"""The house as its checks see it: two units of which the right one is the left one turned over, in two states, with its pipes."""

import dataclasses
import functools
import re

import doors as door_data
import read_model
import services
from building import Building
from layers import ONLY_AFTER, ONLY_TODAY
from levels import WIDTH
from measure import to_line
from shapely.affinity import scale
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

NEEDS_REAL_PLAN = ("L sofa",)  # things whose plan is not a rectangle


@dataclasses.dataclass(frozen=True)
class State:
    """A time in the life of the house. key: how doors.py calls it. gone: layers that are not there then."""

    key: str
    name: str
    gone: tuple


TODAY, AFTER = State("t", "today", ONLY_AFTER), State("s", "after the split", ONLY_TODAY)
STATES = (TODAY, AFTER)


class Unit(Building):
    """One half. Its data are written for the left one, so x() turns a place in the data into a place in the world."""

    def __init__(self, solids, letter):
        super().__init__(solids)
        self.letter, self.turned = letter, letter == "B"
        self.name = "Unit " + letter

    def x(self, x):
        return WIDTH - x if self.turned else x

    def plan(self, solid):
        """What a solid covers of the floor, in the coordinates of the data."""
        if solid.name.startswith(NEEDS_REAL_PLAN):
            flat = solid.mesh.triangles[abs(solid.mesh.face_normals[:, 2]) > 0.9][:, :, :2]
            shape = unary_union([Polygon(t).buffer(1e-6) for t in flat])
            return scale(shape, -1, 1, origin=(WIDTH / 2, 0)) if self.turned else shape
        a, b = sorted((self.x(solid.lo[0]), self.x(solid.hi[0])))
        return box(a, solid.lo[1], b, solid.hi[1])

    def uses(self, door, state):
        """Whether a door hangs in this unit then."""
        return self.letter + state.key in door["use"]


class Pipes:
    """The runs of services.py, and which of them meet. A name in a list proves nothing: an END of one has to lie on the other."""

    CARRIES = {"vent": "soil", "waste": "soil", "hot": "cold"}  # what flows together in the end
    FAMILY = CARRIES | {"cond": "ac"}  # what is laid by the same rules
    APART = ("duct", "ac", "air", "cond", "spout")  # these are never joined to each other
    TOUCHES = 0.06  # metres from the end of one pipe to the axis of the other

    def __init__(self, runs):
        self.runs = {p["name"]: p for p in runs}
        self.joined = {frozenset((a["name"], b["name"])) for a in runs for b in runs if a is not b and self._meet(a, b)}

    def _meet(self, a, b):
        same = self.carries(a) == self.carries(b) and self.carries(a) not in self.APART
        return same and min(to_line(a["pts"][0], b["pts"]), to_line(a["pts"][-1], b["pts"])) < self.TOUCHES

    def carries(self, run):
        return self.CARRIES.get(run["sys"], run["sys"])

    def __iter__(self):
        return iter(self.runs.values())

    def __getitem__(self, name):
        return self.runs[name]

    def of(self, *systems):
        return [p for p in self if p["sys"] in systems]

    @staticmethod
    def is_one(solid):
        """Pieces of a pipe are called "<its name> #<number>"."""
        return "#" in solid.name

    def run(self, solid):
        return self.runs[solid.name.split(" #")[0]]

    def family(self, solid):
        system = self.run(solid)["sys"]
        return self.FAMILY.get(system, system)

    def reached_from(self, start, *systems):
        """Everything that water gets to from one pipe, through real joints."""
        found, todo = {start}, [start]
        while todo:
            here = todo.pop()
            for name, run in self.runs.items():
                if name not in found and run["sys"] in systems and frozenset((here, name)) in self.joined:
                    found.add(name)
                    todo.append(name)
        return found


class House(Building):
    def __init__(self, reading):
        super().__init__(reading.solids)
        self.open_edges = reading.open_edges
        self.left = Unit([s for s in self if s.group.startswith("Unit A")], "A")
        self.right = Unit([s for s in self if s.group.startswith("Unit B")], "B")
        self.units = (self.left, self.right)
        self.pipes = Pipes(services.PIPES)
        self.doors, self.rooms = door_data.DOORS, door_data.ROOMS
        self.devices = services.DEV

    def then(self, state):
        """The numbers of the solids that are there in a state."""
        return [i for i, s in enumerate(self.solids) if s.layer not in state.gone]

    def device(self, unit, device):
        return unit.named(f"{device['id']} {device['kind']}")

    @functools.cached_property
    def contacts(self):
        from .contacts import Contacts

        return Contacts(self)


def bare(name):
    """A name without the numbers that cutting a solid into pieces has added."""
    return re.sub(r"( render \d+)?( \d+)?$", "", name)


def read(model):
    """The house from a saved .skp, from a .json model, or from the data of one."""
    return House(read_model.from_data(model) if isinstance(model, dict) else read_model.load(model))
