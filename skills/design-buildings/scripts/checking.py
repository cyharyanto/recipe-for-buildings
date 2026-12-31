#!/usr/bin/env python3
"""Runs the checks that a building brings, and keeps what they found for the wishes that they serve.

  python3 checking.py MODEL CHECKS [--evidence FOLDER --design FINGERPRINT]

CHECKS is a Python package of the building. It has read(MODEL), which returns the building as its checks want to see it, and its modules
hold checks like this one:

  @check("what must hold, in words", serves=["id-of-a-wish"])
  def a_name(building):
      yield Seen(f"{len(looked_at)} looked at")
      for one in looked_at: ...
          yield f"{one.name}: what is wrong, measured"

What a check yields as text is a finding. Excused is one that has a reason to be there: it is told with its reason, how often that reason
was used, and the largest case, because a reason that is too wide hides what it was not made for. Seen tells what it looked at. A check that says nothing about what it saw has not looked, and
that is a finding too: a pass must be told apart from a look that never happened. So is a check that breaks down.
"""

import argparse
import dataclasses
import importlib
import pathlib
import sys
import traceback

from evidence import Looks
from intent import CHECKS as WHO

SHOWN = 46  # findings of one check that are printed
COULD_NOT_LOOK = "this check could not look"


class Seen(str):
    """What a check looked at, or how much is to spare. Not a finding."""


@dataclasses.dataclass(frozen=True)
class Excused:
    """A finding that somebody has a reason for. size orders the cases, in whatever unit the check measures"""

    why: str
    what: str
    size: float = 0.0


@dataclasses.dataclass(frozen=True)
class Check:
    name: str
    serves: tuple
    function: object


@dataclasses.dataclass(frozen=True)
class Result:
    check: Check
    seen: tuple
    findings: tuple
    excused: tuple = ()

    @property
    def passed(self):
        return not self.findings

    @property
    def excuses(self):
        """[(reason, how many, the largest case)], the most used first"""
        by = {}
        for one in self.excused:
            by.setdefault(one.why, []).append(one)
        return sorted(((why, len(ones), max(ones, key=lambda o: o.size).what) for why, ones in by.items()), key=lambda e: (-e[1], e[0]))

    def __str__(self):
        head = f"{'PASS' if self.passed else 'FAIL'} {self.check.name}: {'; '.join(self.seen) or 'saw nothing'}"
        more = [f"        ... {len(self.findings) - SHOWN} more"] if len(self.findings) > SHOWN else []
        reasons = [f"        excused {n} x {why}; the largest: {what}" for why, n, what in self.excuses]
        return "\n".join([head, *(f"        {f}" for f in self.findings[:SHOWN]), *more, *reasons])


REGISTERED = []


def check(name, serves=()):
    """Marks a function as a check. serves: ids of the wishes and decisions in brief.json that it looks after."""

    def register(function):
        REGISTERED.append(Check(name, tuple(serves), function))
        return function

    return register


def run_one(one, building):
    seen, findings, excused = [], [], []
    try:
        for said in one.function(building):
            if isinstance(said, Excused):
                excused.append(said)
            else:
                (seen if isinstance(said, Seen) else findings).append(str(said))
    except Exception as error:  # a slip in one check must not keep the others from looking
        at = traceback.extract_tb(error.__traceback__)[-1]
        findings.append(f"{COULD_NOT_LOOK}: {type(error).__name__}: {error} ({at.name}, line {at.lineno})")
    else:
        if not seen:
            findings.append("this check does not say what it looked at")
    return Result(one, tuple(seen), tuple(findings), tuple(excused))


def run(building, checks):
    return [run_one(one, building) for one in checks]


def by_wish(results):
    """{wish: findings}. What serves no wish stands under the empty name."""
    out = {}
    for r in results:
        for wish in r.check.serves or ("",):
            out.setdefault(wish, []).extend(f"{r.check.name}: {f}" for f in r.findings)
    return out


def load(package):
    """(read, checks) of a building's package."""
    path = pathlib.Path(package).resolve()
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    REGISTERED.clear()
    for name in [n for n in sys.modules if n == path.name or n.startswith(path.name + ".")]:
        del sys.modules[name]
    module = importlib.import_module(path.name)
    return module.read, list(REGISTERED)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("checks")
    ap.add_argument("--evidence")
    ap.add_argument("--design", default="")
    a = ap.parse_args()
    read, checks = load(a.checks)
    results = run(read(a.model), checks)
    print("\n".join(map(str, results)))
    failed = [r for r in results if not r.passed]
    print("\n" + (f"{len(failed)} of {len(results)} checks failed" if failed else f"ALL {len(results)} CHECKS PASS"))
    if a.evidence:
        Looks(a.evidence).record(WHO, a.design, f"{len(results)} checks", by_wish(results))
    sys.exit(bool(failed))


if __name__ == "__main__":
    # the building's checks import this file by its name, so the registry they fill must be the one that is read
    import checking

    checking.main()
