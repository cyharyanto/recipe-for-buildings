"""What changes when one home becomes two, and what does not."""

import layers as ly
import numpy as np
from checking import Seen, check
from levels import BORDER, F1, F2, STAIR
from units import AFTER, TODAY

from .view import CONFIGS

NEEDS = {
    "a place to sleep on the ground floor": "Bed ",
    "a kitchen sink": "Sink ",
    "a hob": "Gas hob",
    "a fridge": "Fridge",
    "a table": "Table ",
    "a toilet": "Toilet",
    "a shower": "Shower ",
    "a washing machine": "Washing",
    "a stair": None,
    "a panel for electricity": "Panel, 18",
    "a tank for water": "Water tank",
    "a pump": "Pressure pump",
    "a septic unit": "Septic",
    "a front door": "Front door",
    "a place to dry laundry": "Drying",
}


@check("After the split each half is a whole home", serves=["each-configuration", "split-on-the-border"])
def whole(home):
    for name in ("left after the split", "right after the split"):
        units = home.units_in(name)
        solids = home.config(name)
        for what, word in NEEDS.items():
            if word is None:
                ok = any(s.name == "Tangga landing" for s in solids)
            else:
                ok = any(u["comp"].startswith(word) for u in units)
            if not ok:
                yield f"{name}: there is no {what[2:] if what.startswith('a ') else what}"
    yield Seen(f"{len(NEEDS)} things that a home needs, looked for in both")


@check("No pipe, cable or wall is shared after the split", serves=["split-on-the-border"])
def nothing_shared(home):
    shared = [s for s in home if s.group == "S" and s.layer == ly.TODAY[:2]]
    links = [s for s in shared if s.name.startswith("Sambungan")]
    for s in links:
        for h in "LR":
            valves = [v for v in home if v.group == h and v.name.startswith("Keran henti antar unit")]
            if "air" in s.name.split() and not valves:
                yield f"{s.name} has no valve at {h}"
    for name in ("left after the split", "right after the split"):
        for s in home.config(name):
            if s.lo[0] < BORDER - 1e-4 < BORDER + 1e-4 < s.hi[0]:
                yield f"{name}: {s.group} {s.name} crosses the border"
    yield Seen(f"{len(shared)} pieces that join the halves today, all on one layer; {len(links)} of them are pipes and cables")


@check("The openings between the halves are closed after the split, and nothing that carries is touched", serves=["split-on-the-border", "structure"])
def closed(home):
    for h in "LR":
        shut = [s for s in home if s.group == h and s.layer == ly.AFTER[:2] and s.name.startswith("Penutup bukaan")]
        if len(shut) != 3:
            yield f"{h}: {len(shut)} openings are closed, and there are three"
    touched = [
        s.name
        for s in home
        if s.layer in (ly.TODAY[:2], ly.AFTER[:2]) and s.name.startswith(("Kolom", "Balok lt", "Balok atap", "Balok anak", "Pelat", "Rusuk"))
    ]
    yield from (f"{n} carries, and belongs to one configuration only" for n in touched)
    u0, y0, y1 = STAIR
    box = (BORDER + u0 + 0.12, BORDER + u0 + 2.9, y0 + 0.05, y1 - 0.05, 2.95, 3.6)
    way = [s for s in home.config("today") if s.group == "R" and (s.lo < box[1::2]).all() and (s.hi > box[::2]).all() and home.shares(s, box) > 0.1]
    if way:
        yield f"{way[0].name} lies where the second stair goes through the floor"
    yield Seen("three openings in each half; nothing lies in the place of the second stair")


@check("While the second stair is built, everybody still has bed, bath, kitchen and a way out", serves=["each-configuration", "split-on-the-border"])
def meanwhile(home):
    """The work happens in the right half. The left one has a stair, and the upper opening between the halves is closed last."""
    left = home.units_in("left after the split")
    beds = [u for u in left if u["comp"].startswith("Bed ")]
    for word in ("Toilet", "Shower ", "Sink ", "Gas hob", "Fridge", "Front door"):
        if not any(u["comp"].startswith(word) for u in left):
            yield f"while the right half is a building site, the left one has no {word.strip().lower()}"
    if not any(s.name == "Tangga landing" and s.group == "L" and s.layer == ly.STAIR[:2] for s in home):
        yield "the left stair is not there today"
    places = sum(2 if any(k in u["comp"] for k in ("140", "160")) else 1 for u in beds)
    yield Seen(
        f"{places} people sleep in the left half meanwhile; the four of the upper right rooms reach them through the upper opening until its wall is closed"
    )


assert np and F1 < F2 and AFTER != TODAY and CONFIGS
