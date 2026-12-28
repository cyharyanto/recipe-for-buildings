"""Doors open fully, leave a way when they stand open, and hide no switch."""

import doors
import numpy as np
import trimesh
from checking import Seen, check
from layers import SWINGS
from measure import boxes_overlap, shared, shared_with_box
from shapely.geometry import Polygon, box

from .view import STATES, TODAY

FREE = 0.60  # metres that stay free before a doorway
FACES = {"+x": (1, 0), "-x": (-1, 0), "+y": (0, 1), "-y": (0, -1)}


def swept(door, unit):
    """Everything that the leaf passes over, from shut to fully open, as a body in the world."""
    plan = [(unit.x(x), y) for x, y in doors.sweep(door).exterior.coords[:-1]]
    low, high = door["z"] + 0.02, door["z"] + door["lh"]
    body = trimesh.creation.extrude_polygon(Polygon(plan), high - low)
    body.apply_translation([0, 0, low])
    return body


def before(door):
    """The floor on both sides of a doorway."""
    (a, b), (w0, w1) = door["o"], door["w"]
    along, across = (a + 0.05, b - 0.05), (w0 - FREE, w1 + FREE)
    return box(across[0], along[0], across[1], along[1]) if door["ax"] == 0 else box(along[0], across[0], along[1], across[1])


def same_floor(a, b):
    return abs(a["z"] - b["z"]) < 0.1


@check("hinged doors swing fully open without touching anything", serves=["doors-and-rooms"])
def swing(house):
    yield Seen(f"{len(house.doors)} doors, today and after the split")
    for door in house.doors:
        for unit in house.units:
            for state in STATES:
                if not unit.uses(door, state):
                    continue
                leaf = swept(door, unit)
                for s in house.off(*SWINGS, *state.gone):
                    if s.name.endswith("swing") or (s.group.startswith(unit.name) and s.name.startswith(door["name"])):
                        continue
                    if boxes_overlap(s.lo, s.hi, *leaf.bounds, 0.001) and (hit := shared(s.mesh, leaf, 2e-6)):
                        yield f"{unit.name} {door['name']}, {state.name}: hits {s.name} ({hit.volume * 1000:.2f} l at {hit.bounds.mean(0).round(2).tolist()})"


@check("no open door meets another or closes off a doorway", serves=["doors-and-rooms"])
def doors_together(house):
    yield Seen(f"{len(house.doors)} doors")
    for i, a in enumerate(house.doors):
        for b in house.doors[i + 1 :]:
            if not a["use"] & b["use"] or not same_floor(a, b):
                continue
            if doors.sweep(a).intersection(doors.sweep(b)).area > 1e-4:
                yield f"{a['name']} and {b['name']} swing into each other"
            for one, other in ((a, b), (b, a)):
                if doors.leaf_open(one).intersection(before(other)).area > 1e-4:
                    yield f"{one['name']}, left open, stands in front of {other['name']}"


def is_behind(switch, door):
    """Whether somebody would have to close the door to find the switch."""
    (hx, hy), along = doors.hinge(door)
    face = FACES[switch["f"]]
    same_wall = face[door["ax"]] * door["way"] > 0
    past_hinge = ((switch["x"] - hx) if door["ax"] == 1 else (switch["y"] - hy)) * along < 0
    at_hand = abs(switch["z"] - 1.2 - door["z"]) < 0.3
    spot = box(switch["x"] - 0.01, switch["y"] - 0.01, switch["x"] + 0.01, switch["y"] + 0.01)
    return at_hand and same_wall and past_hinge and doors.leaf_open(door).distance(spot) < 0.30


@check("no switch hides behind an open door", serves=["doors-and-rooms", "services-of-today"])
def switches_in_sight(house):
    switches = [d for d in house.devices if d["kind"] == "switch"]
    yield Seen(f"{len(switches)} switches")
    yield from (f"{s['id']} is behind {d['name']} when that stands open" for s in switches for d in house.doors if is_behind(s, d))


@check("every glass door is clear on both sides", serves=["doors-and-rooms", "glass-doors-to-the-yard"])
def glass_doors_clear(house):
    frames = [(u, s) for u in house.units for s in u if "lass door" in s.name and s.name.endswith("frame")]
    yield Seen(f"{len(frames)} glass doors, {FREE} m")
    inset = np.array([0.06, -FREE, 0.15])
    for unit, frame in frames:
        lo, hi = frame.lo + inset, frame.hi - np.array([0.06, -FREE, 0.10])
        own = frame.name[: -len(" frame")]
        for s in unit.off(*TODAY.gone, *SWINGS):
            if not s.name.startswith((own, "Raised sill")) and (hit := shared_with_box(s, lo, hi, by=0.01, least=1e-4)):
                yield f"{unit.name} {frame.name}: {s.name} stands in the way ({hit.volume * 1000:.1f} l)"


@check("the balcony door folds back to the side wall, away from the way out", serves=["doors-and-rooms"])
def balcony_door(house):
    door = doors.BY["Hall balcony door"]
    (x, _), _ = doors.hinge(door)
    yield Seen(f"hinge at {x:.2f} m, side wall at 3.00")
    if door["hinge"] != "lo" or abs(x - 3.0) >= abs(x - 5.925):
        yield "its hinge is on the wrong side"
