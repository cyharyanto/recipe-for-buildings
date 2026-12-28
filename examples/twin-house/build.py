#!/usr/bin/env python3
"""Everything that belongs to the twin house, from its data to its files.

  python3 build.py sketch             the model as it is now, in seconds, with nothing tested: for taste. Its name says so
  python3 build.py check              calculate the frame, test the bars, test the house. About 15 seconds
  python3 build.py trial              break the house on purpose and see whether the checks notice. About a minute
  python3 build.py solver             the same frame in OpenSees, to compare
  python3 build.py assumptions        what weaker soil or stronger earthquakes do to it
  python3 build.py drawings [COVER]   the drawing set as PDF, with a picture as its cover
  python3 build.py quantities         the workbook; open and save it in Excel or LibreOffice, so that its formulas are computed
  python3 build.py sketchup           both SketchUp files, tested after writing. Needs SketchUp's library, see sketchup.py
  python3 build.py rooms              a pack for each room, for the inspectors

What others will work with - drawings, quantities, SketchUp files - is made only from a design that has just passed the frame rules, the bars and the house checks. When one fails,
no such file appears, so that nobody can take a design that cannot be built for a finished one.
Not part of this gate, and run by hand: trial, solver, assumptions, and the inspectors.

Add --out FOLDER to choose where the files go; without it, to out/ beside this file.
"""

import argparse
import concurrent.futures
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
SKILL = HERE.parent.parent / "skills/design-buildings/scripts"
ENV = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, (SKILL, HERE, HERE / "structure"))), OMP_NUM_THREADS="1")


def run(what, *command):
    """Runs one step. Returns (what, did it succeed, what it said)."""
    r = subprocess.run([sys.executable, *map(str, command)], cwd=HERE, env=ENV, capture_output=True, text=True)
    return what, r.returncode == 0, (r.stdout + r.stderr).strip()


def together(*jobs):
    """Steps that do not need each other, side by side. Any failure stops the build, after all have told what they found.
    What each one said is kept whole under reports/, because the numbers in it are what an engineer wants to read."""
    with concurrent.futures.ThreadPoolExecutor() as pool:
        results = list(pool.map(lambda j: run(*j), jobs))
    for what, ok, said in results:
        REPORTS.mkdir(parents=True, exist_ok=True)
        (REPORTS / (re.sub(r"\W+", "-", what) + ".txt")).write_text(NOTE + "\n\n" + said + "\n", encoding="utf-8")
        print(f"== {what}: {'ok' if ok else 'FAILED'}")
        print("\n".join(said.splitlines()[-4:] if ok else said.splitlines()[-60:]))
    if not all(ok for _, ok, _ in results):
        raise SystemExit("BUILD STOPPED")


REPORTS = HERE / "out/reports"
NOTE = "Draft for review. Not for construction. No engineer has checked it."


def design_passes(out):
    """The gate before anything is handed over: frame, bars and house, from the data as it is now."""
    model = out / "twin-house.json"
    together(("house as solids", "house.py", model), ("concrete rules", "structure/concrete.py"), ("bars", "structure/bars.py"))
    together(("house checks", "house_checks.py", model))


def hand_over(out, *jobs):
    """Makes files in a folder aside, and moves them to their place when all of them came out right. Jobs: (what, script, file name, more ...)."""
    aside = out / "not-ready"
    shutil.rmtree(aside, ignore_errors=True)
    aside.mkdir(parents=True)
    together(*((what, script, *(aside / x[1:] if isinstance(x, str) and x.startswith(">") else x for x in rest)) for what, script, *rest in jobs))
    return aside


def ready(aside):
    for f in aside.iterdir():
        f.replace(aside.parent / f.name)
    aside.rmdir()


def main():
    global REPORTS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices="sketch check trial solver assumptions drawings quantities sketchup rooms".split())
    ap.add_argument("cover", nargs="?")
    ap.add_argument("--out", type=pathlib.Path, default=HERE / "out")
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    REPORTS = out / "reports"
    model, bars = out / "twin-house.json", out / "twin-house-structure.json"
    if a.what == "sketch":
        together(("house as solids", "house.py", model))
        together(("sketch for Blender", SKILL / "to_blender.py", model, out / "sketch-not-checked.glb"))
        if "SKETCHUP_API" in ENV:
            together(("sketch for SketchUp", SKILL / "sketchup.py", model, out / "sketch-not-checked.skp"))
        print("This is for taste. Nothing in it was tested, and nobody should price it or build from it.")
    elif a.what == "check":
        design_passes(out)
    elif a.what == "trial":
        together(("house as solids", "house.py", model))
        together(("planted faults", SKILL / "try_checks.py", model, "house_checks.py", "faults.py"))
    elif a.what == "solver":
        together(("second solver", "structure/second_solver.py"))
    elif a.what == "assumptions":
        together(("other soil, other earthquakes", "structure/assumptions.py"))
    elif a.what == "drawings":
        cover = [pathlib.Path(a.cover).resolve()] if a.cover else []
        design_passes(out)
        ready(hand_over(out, ("drawings", "structure/sheets.py", ">drawings.pdf", *cover)))
    elif a.what == "quantities":
        design_passes(out)
        ready(hand_over(out, ("quantities", "structure/quantities.py", ">quantities.xlsx")))
    elif a.what == "sketchup":
        design_passes(out)
        together(("bars as solids", "structure/rebar_model.py", bars))
        aside = hand_over(
            out,
            ("house to SketchUp", SKILL / "sketchup.py", model, ">twin-house.skp"),
            ("bars to SketchUp", SKILL / "sketchup.py", bars, ">twin-house-structure.skp"),
        )
        together(("checks of the saved SketchUp file", "house_checks.py", aside / "twin-house.skp"))
        ready(aside)
    elif a.what == "rooms":
        together(("house as solids", "house.py", model))
        together(("room packs", SKILL / "room_packs.py", model, "rooms.json", out / "rooms"))


if __name__ == "__main__":
    main()
