#!/usr/bin/env python3
"""Asks the draft of option_e.py what the checks of this house ask, and whether they notice a fault in it.

    python3 option_e_checks.py FOLDER                 asks, and writes the page option-e/what-was-checked.txt. FOLDER is the one of option_e.py
    python3 option_e_checks.py FOLDER --planted       plants faults in copies of the draft. Some of them stood in it before these checks were asked
    python3 option_e_checks.py FOLDER quick           what CI asks: is the page about this very draft, and do the checks of seconds still hold
    python3 option_e_checks.py FOLDER only whole siting ...      some of the checks, and no page

The programs are those of the house. Names of rooms that the draft does not have are replaced for the walk, see option_e.py. A program that is not
asked here is named on the page, and no wish that it looks after holds.
"""

import concurrent.futures
import copy
import json
import pathlib
import subprocess
import sys

import numpy as np
import option_e as E

import intent  # isort: skip - option_e.py knows the way to the tools
from evidence import Looks, Verdicts, fingerprint
from home_checks import ASKED

P, HERE, WISHES = E.P, E.HERE, E.WISHES
PAGE = WISHES / "what-was-checked.txt"
WHEELS = {  # no wheel meets a step between these, and the way is no longer than this: metres
    ("Driver's door, car 1", "Laundry"): 20.0,
    ("Driver's door, car 4", "Laundry"): 16.0,
    ("Bed of the grandparents", "Holy Family corner"): 40.0,
}


# ---- each check: what it finds, as a list of words
def siting(data, file=None, change=None):
    """What the roofs cover, how high they stand and how far from each boundary"""
    d = E.load("dimensions")
    book = d["Book"]()
    d["siting"](d["Model"](data), book)
    return [f"{what}: {value}, {limit}" for _, what, value, ok, limit, _ in book.lines if not ok]


def measured(data):
    d = E.load("dimensions")
    book = d["Book"]()
    d["siting"](d["Model"](data), book)
    return [f"{what}: {value}, {limit} ({source.split(',')[0]})" for _, what, value, _, limit, source in book.lines]


def whole(data, file=None, change=None):
    return [f"nothing lies at x {x0} to {x1}, y {y0} to {y1}" for x0, x1, y0, y1, _ in E.load("whole")["holes"](data["parts"])]


def planting(data, file=None, change=None):
    p = E.load("planting")
    got = [*p["plants"](data), *(change or [])]
    return [
        *E.out_of_place(data, change or []),  # the draft's own are asked when they are planted
        *(f"a child climbs {q[0]} near a fence to the water" for q in p["climbable"](got, p["fences_of"](data))),
        *(f"{k} at {x}, {y} hangs into the path" for k, x, y, _ in p["in_the_way"](got)),
        *(f"{k} at {x}, {y} grows through the bridge" for k, x, y in p["through_the_bridge"](got)),
        *(f"the path runs beside a bare wall from y {a} to {b}" for a, b in p["bare_stretches"](got)),
        *(f"{q[0]} hides the sea from whoever swims" for q in p["before_the_sea"](data, got)),
    ]


def held(data, file=None, change=None):
    return E.load("held")["report"](data)[0]


def through(data, file=None, change=None):
    t = E.load("through")
    return [f"{a} / {b}" for a, b, *_ in t["faults"](t["Solids"](data))]


def street(data, file, change=None):
    """What somebody sees of the upper storey who passes before the plot. The checked home shows nothing there"""
    w, out = E.load("walk"), []
    for name in ("upper", "wing"):  # the roofs of the upper storey, as somebody sees them who passes before the plot
        keep, P.ROOFS["upper"] = P.ROOFS["upper"], P.ROOFS[name]
        try:
            most = max(share for x, share in w["seen_from_street"](file, change).items() if 0 <= x <= P.WIDE)
        finally:
            P.ROOFS["upper"] = keep
        if most > 0.02:
            out.append(f"{most:.0%} of the roof {'over movies and games' if name == 'wing' else 'at the back'} is seen from the street before the plot")
    return out


def walk(data, file, change=None):
    w = E.load("walk")
    lost, edges, water = w["verdict"](file, change)
    out = [f"no way: {q}" for q in lost if not q.endswith(", without a step")]  # a house with an upper floor and no lift has such places
    out += [f"an open edge: {q}" for q in edges] + [f"a small child gets to: {q}" for q in water]
    z, h, wet, *_ = w["columns"](file, change=change)
    ok = w["room_for"](z, h, wet, (0.35,)) >= 0.35
    above, h_above, wet_above, *_ = w["columns"](file, change=change, upper=True)
    free = w["room_for"](above, h_above, wet_above, (0.25,)) >= 0.25
    for name, at in E.NEW_ABOVE.items():  # a place upstairs is reached on its own floor, and not one storey below
        floor, k = P.ROOMS[w["room_at"](at)][4], w["nearest"](free, at)
        if k is None or not abs(above[np.unravel_index(k, above.shape)] - floor) < 0.1:
            out.append(f"no floor to stand on: {name}")
    for (a, b), longest in WHEELS.items():
        i, j = (w["nearest"](ok, w["PLACES"][n]) for n in (a, b))
        metres = w["dijkstra"](w["graph"](z, ok, 0.03), indices=i)[j] if i is not None and j is not None else float("inf")
        if not metres <= longest:
            out.append(f"a wheel does not get from {a} to {b} within {longest:.0f} m without a step: {metres:.0f} m")
    return out


CHECKS = {f.__name__: f for f in (siting, whole, planting, held, through, walk, street)}
QUICK = ("siting", "whole", "planting")
SERVES = {  # the new wishes, and who looks after them
    "garage-two-by-two": ("walk",),
    "holy-family": ("walk", "through"),
    "more-shade-and-green": ("planting",),
    "larger-above-and-not-wider": ("siting",),
    "discreet": ("street",),
}
ABOUT = {("holy-family", "through"): "Holy Family"}  # only what this program says about it


# ---- faults that somebody could make, and who has to notice them
def without(start):
    return lambda data: dict(data, parts=[p for p in data["parts"] if not p["name"].startswith(start)])


def with_box(name, tag, material, x0, x1, y0, y1, z0, z1):
    def add(data):
        outline = [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]]
        return dict(data, parts=[*data["parts"], dict(group="Home", name=name, tag=tag, material=material, outline=outline, holes=[], vec=[0, 0, z1 - z0])])

    return add


def moved(start, by):
    def move(data):
        data = copy.deepcopy(data)
        for p in data["parts"]:
            if p["name"].startswith(start):
                p["outline"] = [[a + b for a, b in zip(q, by)] for q in p["outline"]]
                p["holes"] = [[[a + b for a, b in zip(q, by)] for q in h] for h in p["holes"]]
        return data

    return move


box_ = lambda name, tag, *q: dict(add=(name, "Timber", tag, q))
STEEPER = [("Roof", "Metal", "06 Roof", (4.0, 10.0, 30.0 + 0.5 * k, 30.5 + 0.5 * k, 5.0, 6.4 + 0.5 * P.SLOPE * k)) for k in range(10)]
STOOD = "stood in the draft: "  # until the checks were asked
PLANTED = {
    "walk": {
        STOOD + "the rail of the old landing before the door to the new storey": box_("Rail", "08 Fences", 6.87, 6.90, 28.6, 29.5, P.U, P.U + 1.05),
        STOOD + "a door that stands open across the hall": box_("Leaf", "04 Doors and shutters", 5.62, 6.50, 28.02, 28.06, P.U, P.U + 2.0),
        STOOD + "a step of 10 cm between garage and house": box_("Floor", "02 Floors", 5.5, 6.57, 18.15, 19.0, P.M, P.M + 0.10),
        "a cupboard before the door from the garage": box_("Cupboard", "09 Things", 5.4, 6.7, 17.3, 17.9, E.CARS_AT, E.CARS_AT + 2.0),
        "the floor of movies and games is missing": dict(without="Floor of movies and games"),
        "a wardrobe before the corner for prayer": box_("Wardrobe", "09 Things", 6.7, 8.0, 37.6, 38.3, P.D, P.D + 2.0),
    },
    "planting": {
        STOOD + "a tree fern in the garden path": [("tree fern", 19.45, 21.9, 2.6, 0.0)],
        STOOD + "a shrub at the pond that hangs into the path": [("cordyline", 19.66, 37.5, 1.3, 0.0)],
        STOOD + "a small tree in the paving of the way to the porch": [("native gardenia", 11.0, 5.5, 3.2, 0.0)],
        STOOD + "a rush that grows through the bridge": [("mat rush", 16.806, 21.755, 0.8, 0.0)],
        "a small tree that a child climbs beside the glass of the pool": [("native gardenia", 0.71, 44.27, 3.0, 0.0)],
    },
    "through": {
        STOOD + "a curtain where the corner for prayer is": with_box("Curtain", "41 Edges and trims", "Linen", 7.0, 7.3, 38.98, 39.10, P.D, P.D + 2.3),
        "a car half in the wall of the garage": moved("Car in the garage 3", (0.9, 0, 0)),
    },
    "held": {
        STOOD + "the shelf for prayer without what carries it": without("Holy Family corner, cabinet"),
        STOOD + "the beam of the porch beside its posts": moved("Beam of the porch roof", (0, -0.19, 0)),
        "a bicycle 10 cm above the floor": moved("Bicycle 2", (0, 0, 0.10)),
    },
    "whole": {
        STOOD + "no ground beside the steps to the court": without("Bed beside the steps"),
        "the way beside the home begins too late": without("Way beside the home 1"),
    },
    "street": {"the roof at the back is as steep as the others": dict(add=STEEPER)},
    "siting": {
        "a roof over six more square metres of the court": with_box("Roof over the court", "06 Roof", "Roof", 7.2, 9.2, 22, 25, 3.0, 3.1),
        "a roof that stands 9 m above the ground": with_box("Roof that stands higher", "06 Roof", "Roof", 6, 7, 35, 36, 6.8, 6.9),
    },
}


def planted(job):
    """What a check says about the draft, and about the draft with one fault in it. The walk and the plants are told of the change, the others get a
    changed model"""
    name, what, file = job
    data, fault = json.loads(pathlib.Path(file).read_text(encoding="ascii")), PLANTED[name].get(what)
    if fault is None or name in ("walk", "planting", "street"):
        return CHECKS[name](data, file, fault)
    return CHECKS[name](fault(data), file)


def plant(file, some):
    jobs = [(name, what, str(file)) for name in some for what in (None, *PLANTED[name])]
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        found = dict(zip(jobs, pool.map(planted, jobs)))
    missed = 0
    for (name, what, _), got in found.items():
        if what is None:
            continue
        new = [q for q in got if q not in found[name, None, str(file)]]
        missed += not new
        print(f"{'noticed' if new else 'MISSED '}  {name}: {what}" + (f" | {new[0][:110]}" if new else ""))
    print(f"=> {len(jobs) - len(some)} faults planted, {missed} missed")
    return missed


# ---- the page
STOPS = ("why", "dimensions", "living_checks")  # they ask for rooms and parts by name that the draft does not have, or for a reason of every new thing


def said_by(program, file):
    """The last line of a program of the house that nobody has taught about the draft yet"""
    done = subprocess.run([sys.executable, str(HERE / "option_e.py"), str(file.parent), "ask", program], capture_output=True, text=True)
    return next((line.strip() for line in reversed((done.stdout + done.stderr).splitlines()) if line.strip()), "nothing")[:160]


def name_of(file):
    return fingerprint(HERE / "project.json", file)


def write_page(folder, file, found):
    design = name_of(file)
    (folder / "brief.json").write_text(json.dumps(E.brief_of_the_draft(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    told, looks, verdicts = (intent.Intent.read(folder), Looks(folder / "evidence"), Verdicts(WISHES))
    by_wish, silent = {}, []
    for ask in ASKED:
        for wish in ask.serves:
            lines = found.get(ask.program)
            by_wish.setdefault(wish, []).extend([f"{ask.program} was not asked of the draft"] if lines is None else lines)
        silent += [f"{ask.what} ({ask.program})"] * (ask.program not in (*found, "details", *STOPS))
    for wish, programs in SERVES.items():
        by_wish[wish] = [q for p in programs for q in found[p] if ABOUT.get((wish, p), "") in q]
    looks.record(intent.CHECKS, design, ", ".join(found), by_wish)
    data = json.loads(file.read_text(encoding="ascii"))
    text = [
        "OPTION E, A DRAFT FOR TASTE. NOT FOR CONSTRUCTION. Nobody has calculated it.",
        "",
        f"Design {design}",
        "",
        *intent.heading(told, looks, verdicts, design),
        "",
        "Asked of this design, with the programs of the house:",
        *(f"  {name}: {'holds' if not lines else f'{len(lines)} findings, the first: {lines[0]}'}" for name, lines in found.items()),
        "",
        "Measured on the model:",
        *(f"  {line}" for line in measured(data)),
        "",
        "These run or stop, and nobody has sorted what they say, so nothing that they look after holds:",
        *(f"  {name}: {said_by(name, file)}" for name in ("details", *STOPS)),
        "",
        "Not asked of it, so nothing that they look after holds either:",
        *(f"  {line}" for line in ["the calculation of the structure, its bars and the second solver", *silent]),
        "",
        "What the changed wishes undid, and whether that is meant has to be asked:",
        *(f"  {name}: {line['why_changed']}" for name, line in json.loads((WISHES / "wishes.json").read_text(encoding="utf-8"))["changed"].items()),
        "",
        "What the owner wants and decided, with what the changed wishes add:",
        "",
        intent.as_text(told, looks, verdicts, design),
    ]
    PAGE.write_text("\n".join(text) + "\n", encoding="utf-8")
    print(f"design {design}, written to {PAGE.relative_to(HERE)}")


def main():
    folder = pathlib.Path(sys.argv[1]).resolve()
    file, more = folder / "option-e.json", sys.argv[2:]
    some = list(QUICK) if "quick" in more else [n for n in more if n in CHECKS] or list(CHECKS)
    if "--planted" in more:
        return plant(file, some)
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        found = dict(zip(some, pool.map(planted, [(name, None, str(file)) for name in some])))
    for name, lines in found.items():
        print(f"{name}: {len(lines)} findings", *lines[:3], sep="\n    ")
    if "quick" in more:
        if f"Design {name_of(file)}\n" not in PAGE.read_text(encoding="utf-8"):
            raise SystemExit(f"{PAGE.relative_to(HERE)} is not about design {name_of(file)}. Run option_e_checks.py FOLDER, and keep what it wrote")
    elif "only" not in more:
        write_page(folder, file, found)
    return sum(len(found[n]) for n in some if n not in ("held", "through"))  # these two find what the trades of the checked design left


if __name__ == "__main__":
    sys.exit(bool(main()))
