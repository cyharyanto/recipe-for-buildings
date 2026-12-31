#!/usr/bin/env python3
"""Is it the same home on every computer?   same_everywhere.py MODEL.json [--planted]

Two processors may end the same sum or the same sine a hair apart, about one part in 10^16. That is no other home. But where a program counts
steps, or asks whether a point lies on this side of a face, a hair decides, and a sleeve is suddenly 8 mm longer. Then GitHub builds another
home than the one that was checked, and nobody can say which of them the drawings show. It happened before this program was written.

So the home is built again with such a hair on the lengths, angles and products of numpy that SHAKEN names, and has to come out with the
same fingerprint. What Python adds up by itself, and its module math, are not shaken.
"""

import collections
import json
import pathlib
import re
import runpy
import subprocess
import sys
import tempfile

import numpy as np
from evidence import fingerprint

SHAKEN = "sin cos tan arctan2 arctan arccos arcsin exp log hypot sqrt mean cross dot".split()
SEEDS = (1, 2)


def shake(seed):
    """From now on numpy ends every result up to two units of the last place away"""
    chance = np.random.default_rng(seed)

    def shaky(f):
        def g(*a, **k):
            r = f(*a, **k)
            if isinstance(r, np.ndarray) and r.dtype == float:
                return r * (1 + chance.integers(-2, 3, r.shape) * 2.2e-16)
            if isinstance(r, float):
                return type(r)(r * (1 + int(chance.integers(-2, 3)) * 2.2e-16))
            return r

        return g

    for name in SHAKEN:
        setattr(np, name, shaky(getattr(np, name)))
    np.linalg.norm = shaky(np.linalg.norm)


def same(x, y):
    """Whether two pieces of a model agree to a micrometre"""
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return abs(x - y) < 1e-6
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(map(same, x, y))
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(same(x[k], y[k]) for k in x)
    return x == y


def apart(a, b):
    """The kinds of parts that differ, the most frequent first"""
    if len(a["parts"]) != len(b["parts"]):
        return [f"{len(a['parts'])} parts here, {len(b['parts'])} there"]
    kinds = collections.Counter(re.sub(r"[\d.]+", "#", p["name"])[:60] for p, q in zip(a["parts"], b["parts"]) if not same(p, q))
    return [f"{n} x {k}" for k, n in kinds.most_common(8)] or ["something else than a part"]


if __name__ == "__main__":
    if sys.argv[1] == "--built":  # one home on such a computer: --built SEED OUT.json
        shake(int(sys.argv[2]))
        sys.argv = ["house.py", sys.argv[3], "adults"]
        runpy.run_path("house.py", run_name="__main__")
        sys.exit()
    if "--planted" in sys.argv:
        shake(1)
        steps = {int(np.linalg.norm([0.12, 0.16, 0.0]) / 0.01) for _ in range(40)}
        print("noticed" if len(steps) > 1 else "MISSED ", "a pipe of 0.20 m that is walked in steps of 0.01 m:", sorted(steps))
        sys.exit(len(steps) < 2)
    plain, found = sys.argv[1], []
    with tempfile.TemporaryDirectory() as d:
        shaken = {seed: str(pathlib.Path(d) / f"{seed}.json") for seed in SEEDS}
        runs = [subprocess.Popen([sys.executable, __file__, "--built", str(s), f], stdout=subprocess.DEVNULL) for s, f in shaken.items()]
        if any([r.wait() for r in runs]):  # all of them, also after the first that fails
            sys.exit("the home could not be built with a hair on its sums")
        for f in shaken.values():
            if fingerprint(f) != fingerprint(plain):
                found += apart(*(json.loads(pathlib.Path(q).read_text(encoding="ascii")) for q in (plain, f)))
    print(
        f"=> built {len(SEEDS)} times with a hair on the lengths, angles and products of numpy: {len(found)} kinds of parts come out differently",
        *found,
        sep="\n  ",
    )
    sys.exit(bool(found))
