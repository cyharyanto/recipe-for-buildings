#!/usr/bin/env python3
"""What is known about a plot, how it is known, and what only a visit or a test can tell.

  python3 plot.py BUILDING     the values of its project.json, those first that nobody has measured

**The safe side is the default.** `without_data` in the file of the country holds what to take when nobody has measured. A value that is bolder than
that stops the build, until `bolder_because` says why, in words that the owner has seen.

Every value of the plot begins its `known` with one of the words below. Values that nobody measured are allowed, because a first design has to
begin somewhere. They may not be mistaken for measurements, so they stand by name on the page that comes with every file, each with two things:
whether it was looked up or is a guess of our own, and what supersedes it. There is no date on which it ends. A rule holds until a new edition
takes its place, and a guess holds until somebody measures.
"""

import json
import pathlib
import sys

import standards

SETTLED = {
    "measured": "on the plot, by somebody who is named to the owner",
    "read": "in an official map or rule, for this very place",
    "told": "by the owner or an office",
}
OPEN = {
    "typical": "looked up for places like this, with the source",
    "assumed": "a cautious guess",
    "chosen": "by the designer",
    "made up": "for an example, so that the calculation can be shown",
}
OWN = ("assumed", "chosen", "made up")  # nobody outside stands behind these


def word(value):
    """The word that says how a value is known, or None."""
    return next((w for w in (*SETTLED, *OPEN) if value.get("known", "").lower().startswith(w)), None)


def project(building):
    return json.loads((pathlib.Path(building) / "project.json").read_text(encoding="utf-8"))


def read(building):
    return project(building).get("plot", {})


def look(building):
    """The plot, and what is bolder than the safe side. Stops when a value does not say how it is known, or is bolder without a reason."""
    data = project(building)
    plot = data.get("plot", {}) | guesses(data.get("choices", {}))
    over = bolder(plot, safe_side(data["standard"])) if "standard" in data else []
    bad = faults(plot) + [f"{line}. Take the safe side, have it measured, or say `bolder_because`" for _, line, reason in over if not reason]
    if bad:
        raise SystemExit("\n".join(bad))
    return plot, [line for _, line, _ in over]


def faults(plot):
    out = [f"{name} does not say how it is known. Begin with one of: {', '.join((*SETTLED, *OPEN))}" for name, v in plot.items() if word(v) is None]
    return out + [
        f"{name} was not measured, and does not say what supersedes it. Add `superseded_by`"
        for name, v in plot.items()
        if word(v) in OPEN and not v.get("superseded_by")
    ]


def guesses(choices):
    """Numbers among the choices of the designer that are guesses about the world, such as what soil bears in an earthquake."""
    return {name: v for name, v in choices.items() if word(v) in ("typical", "assumed", "made up")}


def safe_side(country):
    data = json.loads((standards.FOLDER / f"{country}.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.get("without_data", {}).items() if isinstance(v, dict)}


def bolder(plot, safe):
    """Values that nobody measured and that still promise more than the safe side: (name, one line about it, whether somebody gave a reason)."""
    out = []
    for name, v in plot.items():
        if name not in safe or word(v) not in OPEN:
            continue
        limit = safe[name]
        over = (
            v["value"] != limit["value"] if "safer" not in limit else v["value"] > limit["value"] if limit["safer"] == "lower" else v["value"] < limit["value"]
        )
        if over:
            why = v.get("bolder_because", "")
            line = f"{name} = {v['value']} {v.get('unit', '')}, where the safe side is {limit['value']} ({limit.get('known', '')}; {limit['source']})"
            out.append((name, line + (f". Reason given: {why}" if why else ""), bool(why)))
    return out


def unmeasured(plot):
    """One line for each value that a survey, a test or an office still has to replace. Our own guesses come first."""
    lines = []
    for name, v in sorted(plot.items(), key=lambda item: word(item[1]) not in OWN):
        if word(v) in OPEN:
            kind = "OUR OWN GUESS" if word(v) in OWN else "looked up"
            lines.append(
                f"{name} = {v['value']} {v.get('unit', '')}".rstrip() + f" [{kind}] {v['known']}. Holds until: {v.get('superseded_by', 'nobody has said')}"
            )
    return lines


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    plot, over = look(sys.argv[1])
    print("Bolder than the safe side:", *(f"  {line}" for line in over or ["nothing"]), sep="\n")
    print("Nobody has measured:", *(f"  {line}" for line in unmeasured(plot)), sep="\n")
    print("Settled:", *(f"  {name} = {v['value']}: {v['known']}" for name, v in plot.items() if word(v) in SETTLED), sep="\n")
