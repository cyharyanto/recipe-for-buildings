#!/usr/bin/env python3
"""Do the checks of a building notice anything? Breaks its model on purpose, one fault at a time, and runs the checks on each.

  python3 try_checks.py MODEL.json CHECKS.py FAULTS.py

A row of passes says nothing by itself: in the first house, a check accepted pipes by their names, and another a path of which 0 % could be
walked. So a check counts once it has failed for a fault that was planted.

FAULTS.py belongs to the building, because only its agent knows what must hold there. It holds
FAULTS = [("what is wrong, in words", change, "words of the check that should notice"), ...]
and each change(parts) alters the list of solids in place. It returns how many solids it touched; 0 stops the run, because
a fault that was never planted proves nothing.
"""

import concurrent.futures
import copy
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile


def failed(checks, model):
    """The lines of the checks that failed on this model, or None when they broke down."""
    r = subprocess.run([sys.executable, checks, model], capture_output=True, text=True, timeout=300)
    lines = [x[5:] for x in r.stdout.splitlines() if x.startswith("FAIL")]
    return None if r.returncode and not lines else lines


def trial(model, checks, faults, workers=None):
    data = json.loads(pathlib.Path(model).read_text(encoding="utf-8"))
    out = []
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(workers or max(1, (os.cpu_count() or 2) // 2)) as pool:
        jobs = [("nothing", None, pool.submit(failed, checks, str(model)))]
        for i, (what, change, words) in enumerate(faults):
            d = copy.deepcopy(data)
            if not change(d["parts"]):
                raise SystemExit(f"This fault touched nothing: {what}")
            p = os.path.join(tmp, f"{i}.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump(d, f)
            jobs.append((what, words, pool.submit(failed, checks, p)))
        for what, words, job in jobs:
            out.append((what, words, job.result()))
    return out


def report(results):
    """Prints one line for each fault. True when the sound model passes and every fault is noticed by the check that should."""
    good = True
    for what, words, lines in results:
        if lines is None:
            ok, note = False, "the checks broke down"
        elif words is None:
            ok, note = not lines, "passes, as it should" if not lines else "fails without a fault: " + "; ".join(lines)
        else:
            hit = [x for x in lines if words in x]
            ok, note = bool(hit), hit[0] if hit else ("noticed only by: " + "; ".join(lines) if lines else "NOBODY NOTICED")
        good &= ok
        print(f"{'ok  ' if ok else 'MISS'} {what}\n       {note[:150]}")
    return good


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    spec = importlib.util.spec_from_file_location("faults", sys.argv[3])
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    raise SystemExit(not report(trial(sys.argv[1], sys.argv[2], mod.FAULTS)))
