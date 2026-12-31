#!/usr/bin/env python3
"""Do the checks of a building notice anything? Breaks its model on purpose, one fault at a time, and runs the check that has to notice it.

  python3 try_checks.py MODEL.json CHECKS FAULTS.py [--evidence FOLDER --design FINGERPRINT]

A row of passes says nothing by itself, because a check that looks at a name or at nothing passes as well. So a check counts once it has failed for a fault that was planted, and passed on the sound building. The end of the report names the ones that have not.

FAULTS.py belongs to the building, because only its agent knows what must hold there. It holds
FAULTS = [("what is wrong, in words", change, "name of the check that should notice"), ...]
A fourth word may name an excuse of that check, beside which the fault is planted: the excuse has to leave it alone. The end of the report
names the excuses, of every check, beside which nobody has planted anything that was noticed. Each change(parts) alters the list of solids in place. It returns how many solids it touched; 0 stops the run, because
a fault that was never planted proves nothing.
"""

import argparse
import concurrent.futures
import copy
import dataclasses
import importlib.util
import json
import os
import pathlib

import checking
from evidence import Looks

SOUND = "nothing: the building as it is"
WHO = "planted faults"


@dataclasses.dataclass(frozen=True)
class Trial:
    what: str
    expected: str  # the check that should notice, empty for the sound building
    failed: tuple  # the names of the checks that failed, of those that were asked

    @property
    def good(self):
        return self.expected in self.failed if self.expected else not self.failed

    def __str__(self):
        if self.good:
            note = f"noticed by: {self.expected}" if self.expected else "all these checks pass, as they should"
        else:
            note = f"NOT NOTICED by: {self.expected}" if self.expected else f"failed without a fault: {', '.join(self.failed)}"
        return f"{'ok  ' if self.good else 'MISS'} {self.what}\n       {note}"


def _failed(package, asked, data):
    """In a process of its own: which of the checks that were asked fail on this model, and {(check, excuse)} that they used."""
    read, checks = checking.load(package)
    results = checking.run(read(data), [c for c in checks if c.name in asked])
    return tuple(r.check.name for r in results if not r.passed), {(r.check.name, why) for r in results for why, _, _ in r.excuses}


def allowed():
    """How many processors this program may use. Whoever starts it may have given it fewer than the computer has, so that others can go on working"""
    return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 2


def try_faults(data, package, faults, workers=None):
    """(the trials, every check there is, {(check, excuse)} of every check on the sound building)"""
    faults = [fault[:3] for fault in faults]
    known = {c.name for c in checking.load(package)[1]}
    if unknown := {expected for _, _, expected in faults} - known:
        raise SystemExit(f"FAULTS names no such check: {', '.join(sorted(unknown))}")
    cases = [(SOUND, "", data)]
    for what, change, expected in faults:
        broken = copy.deepcopy(data)
        if not change(broken["parts"]):
            raise SystemExit(f"This fault touched nothing: {what}")
        cases.append((what, expected, broken))
    proving = tuple(sorted(known))  # the sound building is asked everything, also for its excuses
    asked = [(expected,) if expected else proving for _, expected, _ in cases]
    with concurrent.futures.ProcessPoolExecutor(workers or max(1, allowed() // 2)) as pool:
        failed = pool.map(_failed, [str(package)] * len(cases), asked, [d for _, _, d in cases])
        answers = list(failed)
    has_to_pass = {expected for _, _, expected in faults}  # on the sound building, or its failing means nothing
    trials = [Trial(what, expected, f if expected else tuple(n for n in f if n in has_to_pass)) for (what, expected, _), (f, _) in zip(cases, answers)]
    return trials, known, answers[0][1]


def load_faults(file):
    spec = importlib.util.spec_from_file_location("faults", file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.FAULTS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("model", "checks", "faults"):
        ap.add_argument(name)
    ap.add_argument("--evidence")
    ap.add_argument("--design", default="")
    a = ap.parse_args()
    data = json.loads(pathlib.Path(a.model).read_text(encoding="utf-8"))
    faults = load_faults(a.faults)
    trials, known, excuses = try_faults(data, a.checks, faults)
    print("\n".join(map(str, trials)))
    proven = {t.expected for t in trials if t.good and t.expected}
    covered = f"{len(proven)} of {len(known)} checks have noticed a planted fault"
    print(f"\n{covered}. Not tried yet:\n" + "\n".join(f"  {name}" for name in sorted(known - proven)))
    named = {(fault[2], fault[3]) for fault in faults if len(fault) > 3}
    if stranger := named - excuses:
        raise SystemExit(f"FAULTS names an excuse that its check did not use: {', '.join(sorted(why for _, why in stranger))}")
    noticed = {t.what for t in trials if t.good}
    beside = {(fault[2], fault[3]) for fault in faults if len(fault) > 3 and fault[0] in noticed}
    if excuses:
        print(f"\n{len(beside)} of {len(excuses)} excuses have a planted fault beside them. Nobody has tried how far these reach:")
        print("\n".join(f"  {name}: {why}" for name, why in sorted(excuses - beside)))
    missed = [t.what for t in trials if not t.good]
    if a.evidence:
        Looks(a.evidence).record(WHO, a.design, covered, {"": missed})
    raise SystemExit(bool(missed))


if __name__ == "__main__":
    main()
