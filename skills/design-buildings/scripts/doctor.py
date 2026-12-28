#!/usr/bin/env python3
"""Checks what this computer has and what a building needs. It only looks, and installs nothing.

python3 doctor.py
"""

import importlib.util
import os
import pathlib
import shutil
import sys

import sketchup

HERE = pathlib.Path(__file__).resolve().parent


def missing_packages(file):
    names = {"pillow": "PIL"}
    wanted = [x.split("==")[0] for x in (HERE / file).read_text(encoding="utf-8").split()]
    return [w for w in wanted if importlib.util.find_spec(names.get(w, w)) is None]


def needs():
    """(for what, thing, is it there, how to get it)"""
    base = missing_packages("requirements.txt")
    yield "design, calculate, check, draw", "Python 3.10 or newer", sys.version_info >= (3, 10), "install python3"
    yield "design, calculate, check, draw", "Python packages", not base, f"uv pip install -r {HERE / 'requirements.txt'}   (missing: {', '.join(base)})"
    yield (
        "a second solver",
        "OpenSees",
        not missing_packages("requirements-second-solver.txt"),
        "uv pip install openseespy; read its licence before commercial use",
    )
    yield "pictures for the room inspectors", "pyvista", not missing_packages("requirements-pictures.txt"), "uv pip install pyvista"
    yield "a SketchUp file", "SketchUp's library", sketchup.library() is not None, "set SKETCHUP_API; the top of sketchup.py tells where the library comes from"
    yield "a SketchUp file", "Python for Windows", sketchup.windows_python() is not None, "set WINDOWS_PYTHON to a python.exe"
    yield (
        "numbers in the workbook",
        "Excel or LibreOffice",
        bool(shutil.which("soffice")) or os.path.exists("/mnt/c/Program Files/Microsoft Office") or os.name == "nt",
        "open the workbook in one of them and save it, so that its formulas are computed",
    )
    yield (
        "the cover image",
        "Blender as a Python package",
        importlib.util.find_spec("bpy") is not None,
        "in an environment of its own: uv pip install bpy --extra-index-url https://download.blender.org/pypi/",
    )


if __name__ == "__main__":
    last = ""
    for purpose, thing, there, how in needs():
        if purpose != last:
            print(f"\nFor {purpose}:")
            last = purpose
        print(f"  {'there  ' if there else 'MISSING'}  {thing}" + ("" if there else f"\n           {how}"))
    print("\nOnly the first group is needed to begin. Each of the others adds one kind of result.")
