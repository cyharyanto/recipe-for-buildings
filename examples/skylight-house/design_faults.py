#!/usr/bin/env python3
"""Some checks ask the design and not the file, such as how much hangs on a circuit. Faults for these are planted in the design.

python3 design_faults.py MODEL.json [--evidence FOLDER --design FINGERPRINT]
"""

import argparse
import dataclasses

import checking
import climate
import plan
from evidence import Looks

WHO = "planted faults in the design"


def unit(home, name, half="L"):
    return next(u for u in home.units if u["name"] == name and u["half"] == half)


def overload(home):
    home.circuits = {k: (h, a, w + (4000 if "kitchen" in k else 0)) for k, (h, a, w) in home.circuits.items()}


def socket_at_the_sink(home):
    s, b = unit(home, "Stopkontak dapur 1"), unit(home, "Bak cuci piring")
    x, y, z = b["ports"][0][1]
    s["ports"] = [("power", (x + 0.2, y - 0.1, z + 0.6))]


def nowhere_for_linen(home):
    home.units = [u for u in home.units if u["name"] != "Lemari linen"]


def large_fridge(home):
    unit(home, "Kulkas")["size"] = (1.20, 1.10, 2.10)


def patch(name, **changes):
    """An opening of the plan with other numbers, for as long as the check looks"""

    def change(_):
        old = list(plan.WALLS)
        plan.WALLS[:] = [dataclasses.replace(w, openings=tuple(dataclasses.replace(o, **changes) if o.name == name else o for o in w.openings)) for w in old]
        return lambda: plan.WALLS.__setitem__(slice(None), old)

    return change


def nobody_told(_):
    from home_checks import rooms

    old, rooms.TOLD = rooms.TOLD, ""
    return lambda: setattr(rooms, "TOLD", old)


FAULTS = [
    ("an oven of 4 kW more on the kitchen circuit", overload, "Every circuit carries what hangs on it"),
    ("a socket above the kitchen sink", socket_at_the_sink, "Water, gas and electricity keep apart"),
    ("no cupboard for linen", nowhere_for_linen, "Everything a household owns has a place"),
    ("a fridge as wide as the door", large_fridge, "What has to come in fits through the door, and up the stair"),
    ("a door opening of 950 mm", patch("P6", b=2.25), "Doors and windows have standard sizes, or say why not"),
    ("a tiny window in the upper bedroom", patch("J8", b=3.70, z1=1.3), "Every room can be aired through openings that may stay open"),
    ("the shortfall in daylight is not told", nobody_told, "Rooms get light from the sky, also when everything around is built up, or the owner is told"),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("--evidence")
    ap.add_argument("--design", default="")
    a = ap.parse_args()
    read, checks = checking.load("home_checks")
    by = {c.name: c for c in checks}
    missed = []
    for what, change, name in FAULTS:
        sound = checking.run_one(by[name], read(a.model))
        home = read(a.model)
        home.units = [dict(u) for u in home.units]
        back = change(home)
        broken = checking.run_one(by[name], home)
        if callable(back):
            back()
        good = sound.passed and not broken.passed
        print(
            f"{'ok  ' if good else 'MISS'} {what}\n       {'noticed by' if good else 'NOT NOTICED by'}: {name}"
            + (f": {broken.findings[0]}" if broken.findings else "")
        )
        missed += [] if good else [what]
    if a.evidence:
        Looks(a.evidence).record(WHO, a.design, f"{len(FAULTS)} checks that ask the design noticed a fault", {"": missed})
    print(f"=> {len(FAULTS) - len(missed)} of {len(FAULTS)} faults in the design were noticed")
    raise SystemExit(bool(missed))


assert climate
if __name__ == "__main__":
    import checking  # noqa: F811 - the checks register themselves under this name

    main()
