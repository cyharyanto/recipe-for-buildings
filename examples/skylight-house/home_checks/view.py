"""The home as its checks see it: the solids of the file, and the units with what they said about their border.

Solids come from the file that is tested. What a unit needs comes from the design, because a file for SketchUp has no place for it."""

import functools

import layers as ly
import manifold3d
import numpy as np
import read_model
import trimesh
from building import Building
from units import AFTER, BOTH, TODAY

CONFIGS = {"today": ("LR", TODAY), "left after the split": ("L", AFTER), "right after the split": ("R", AFTER)}
MOVES = lambda s: s.name.endswith(LEAVES)
LIFTED = lambda s: s.name.endswith(ROLLS) or ", kursi " in s.name  # a chair, a bin or a motorcycle makes room for a ladder
SCENERY = ly.numbers(ly.SITE)
LEAVES = (" leaf", " folding seat", ", folds up", ", let into the leaf", ", opens from outside", ", press and lift")  # they are moved out of the way
ROLLS = (", rolls away",)  # stands there, and is pushed aside by who looks after something


@functools.lru_cache(maxsize=1)
def designed():
    import house
    import services
    import units

    model = house.build()
    return dict(units=units.as_data(), sources=dict(services.SOURCES), circuits=dict(services.CIRCUITS), runs=list(services.RUNS)), model


class Home(Building):
    def __init__(self, reading):
        super().__init__(reading.solids)
        self.open_edges, self.note = reading.open_edges, reading.note
        design, _ = designed()
        self.units, self.sources, self.circuits, self.runs = design["units"], design["sources"], design["circuits"], design["runs"]
        self._solid = {}

    def config(self, name):
        """The solids that stand there in this configuration: of a half after the split only its own"""
        halves, when = CONFIGS[name]
        gone = ly.ONLY_AFTER if when == TODAY else ly.ONLY_TODAY
        return [s for s in self if s.layer not in gone and s.layer not in SCENERY and (s.group in halves or (s.group == "S" and when == TODAY))]

    def units_in(self, name):
        halves, when = CONFIGS[name]
        return [u for u in self.units if u["half"] in halves and u["when"] in (BOTH, when)]

    def of(self, unit):
        """The solids of a unit. A unit that has none in the file is a fault, not an empty answer"""
        name = unit["name"]
        layer = {TODAY: ly.ONLY_TODAY, AFTER: ly.ONLY_AFTER}.get(unit["when"])
        found = [s for s in self if s.group == unit["half"] and (s.name == name or s.name.startswith(name + " ")) and (layer is None or s.layer in layer)]
        longer = [u["name"] for u in self.units if u["name"].startswith(name + " ") and u["half"] == unit["half"]]
        return [s for s in found if not any(s.name == n or s.name.startswith(n + " ") for n in longer)]

    def body(self, s):
        k = id(s)
        if k not in self._solid:
            self._solid[k] = as_manifold(s.mesh)
        return self._solid[k]

    def shares(self, s, box):
        """Volume in litres that a solid has inside a box x0, x1, y0, y1, z0, z1"""
        lo, hi = np.maximum(s.lo, box[::2]), np.minimum(s.hi, box[1::2])
        if (hi - lo <= 1e-4).any():
            return 0.0
        b = manifold3d.Manifold.cube(tuple(float(v) for v in np.subtract(box[1::2], box[::2]))).translate(tuple(float(v) for v in box[::2]))
        return (self.body(s) ^ b).volume() * 1000

    def above(self, s, x, y, z):
        """How high above z this solid begins over the point x, y, or None when it is not over it"""
        if not (s.lo[0] < x < s.hi[0] and s.lo[1] < y < s.hi[1] and s.hi[2] > z + 0.02):
            return None
        if s.mesh.volume > 0.98 * float(np.prod(s.hi - s.lo)):
            return s.lo[2] - z if s.lo[2] > z + 0.02 else None
        thin = manifold3d.Manifold.cube((0.01, 0.01, 6.0)).translate((x - 0.005, y - 0.005, z + 0.02))
        cut = self.body(s) ^ thin
        return cut.bounding_box()[2] - z if cut.volume() > 1e-9 else None


def as_manifold(mesh):
    return manifold3d.Manifold(manifold3d.Mesh(np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces, np.uint32)))


def read(model):
    reading = read_model.from_data(model) if isinstance(model, dict) else read_model.load(model)
    for s in reading.solids:
        if isinstance(s.mesh, trimesh.Trimesh):
            s.mesh.merge_vertices(digits_vertex=6)
    return Home(reading)
