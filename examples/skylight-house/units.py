"""The home as units that each know themselves, and show the rest only their border.

A Kind describes a thing once, in its own axes: x along the wall behind it with 0 in its middle, y away from that wall, z up from what it stands on.
Its border to the rest is all that anybody outside needs to know:

  ports    where something has to arrive or leave: (what, point)
  spaces   what has to stay free around it, and for what: (for what, box). "move" is swept by a part of itself, "use" is where a person is,
           "care" is where somebody reaches it to clean, repair or replace it
  held     what it needs under or behind it: "floor", "wall", "ceiling", "ground"
  apart    from which ports of others it keeps away: (what, metres)
  source   where its size comes from

A Unit is one Kind at one place in the home. The checks ask every unit the same questions at its border, whatever it is.
"""

import dataclasses

import numpy as np
from levels import x_of
from solids import COMP, place
from solids import define as _define

WAYS = {"front": (0, -1), "back": (0, 1), "out": (1, 0), "in": (-1, 0)}  # in the axes of a half: u from the border, y from the street
BOTH, TODAY, AFTER = "both", "today", "after"


@dataclasses.dataclass(frozen=True)
class Kind:
    comp: str
    ports: tuple = ()
    spaces: tuple = ()
    held: str = "floor"
    apart: tuple = ()
    source: str = "a common size, of no maker in particular"
    size: tuple = ()  # as it is bought or carried: width, depth, height
    watts: float = 0
    circuit: str = ""
    stores: float = 0  # room for things, in cubic metres


@dataclasses.dataclass(frozen=True)
class Unit:
    half: str
    name: str
    kind: Kind
    M: tuple
    room: str
    when: str = BOTH
    note: str = ""

    def at(self, point):
        return tuple(float(v) for v in (np.array(self.M) @ np.append(np.asarray(point, float), 1))[:3])

    def box(self, b):
        """A box of its own axes, as it lies in the home: x0, x1, y0, y1, z0, z1. Units only turn by right angles."""
        p, q = np.array(self.at(b[::2])), np.array(self.at(b[1::2]))
        lo, hi = np.minimum(p, q), np.maximum(p, q)
        return tuple(float(v) for pair in zip(lo, hi) for v in pair)


UNITS = []


def define(name, body=(), children=(), about=""):
    """A component. Two things of one name and another shape stop the build: the second would silently get the shape of the first."""
    body = list(body)
    if name in COMP and COMP[name]["body"] != body:
        raise SystemExit(f"two components are called {name!r}, and they differ")
    return _define(name, body, children, about)


def frame(half, u, y, z, way, tilt=0.0):
    """way: where the thing looks, seen from the wall behind it. In the left half everything is turned over, like the building itself.
    tilt: how far it rises in each metre along its own y, for what stands on a slope"""
    a, b = WAYS[way]
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 3] = (b, -a, 0), (a, b, 0), (u, y, z)
    if tilt:
        c, s = np.cos(np.arctan(tilt)), np.sin(np.arctan(tilt))
        M[:3, 1], M[:3, 2] = (a * c, b * c, s), (-s * a, -s * b, c)
    turn = np.diag([1.0 if half == "R" else -1.0, 1.0, 1.0, 1.0])
    turn[0, 3] = x_of(half, 0)
    return turn @ M


def put(half, name, kind, u, y, z, way, tag, room, when=BOTH, note="", tilt=0.0):
    M = frame(half, u, y, z, way, tilt)
    place(half, name, tag, kind.comp, M)
    UNITS.append(Unit(half, name, kind, tuple(map(tuple, M.tolist())), room, when, note))
    return UNITS[-1]


def as_data():
    out = []
    for q in UNITS:
        k = q.kind
        out.append(
            dict(
                half=q.half,
                name=q.name,
                comp=k.comp,
                room=q.room,
                when=q.when,
                held=k.held,
                source=k.source,
                size=k.size,
                watts=k.watts,
                circuit=k.circuit,
                stores=k.stores,
                note=q.note,
            )
            | dict(ports=[(what, q.at(p)) for what, p in k.ports], spaces=[(what, why, q.box(b)) for what, why, b in k.spaces], apart=k.apart)
        )
    return out
