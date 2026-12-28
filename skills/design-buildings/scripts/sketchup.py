#!/usr/bin/env python3
"""Turns a .json model into a SketchUp file, with SketchUp's own library.

  python3 sketchup.py MODEL.json OUT.skp

It needs Windows, or WSL on Windows, and two things that this recipe does not bring:
  SKETCHUP_API   the folder that holds SketchUpAPI.dll and SketchUpCommonPreferences.dll. They belong to Trimble and come with
                 the SketchUp SDK (https://developer.sketchup.com). SketchUp itself does not have to be installed.
  WINDOWS_PYTHON a 64-bit Python for Windows, as python.exe. Not needed when this script already runs on Windows.
The library reopens the file and is asked for the volume of every solid, which it only knows of a closed one. Then read the file with
read_model.py too: it shares no code with the library.
"""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def library():
    """The folder with SketchUp's library, or None."""
    d = os.environ.get("SKETCHUP_API", "")
    return pathlib.Path(d) if d and (pathlib.Path(d) / "SketchUpAPI.dll").exists() else None


def windows_python():
    if os.name == "nt":
        return sys.executable
    p = os.environ.get("WINDOWS_PYTHON", "")
    return p if p and pathlib.Path(p).exists() else None


def write(model, out):
    folder, python = library(), windows_python()
    if not folder:
        raise SystemExit("Set SKETCHUP_API to the folder that holds SketchUpAPI.dll. The top of sketchup.py tells where it comes from")
    if not python:
        raise SystemExit("Set WINDOWS_PYTHON to a python.exe for Windows")
    # Windows programs read a drive of Windows, so the work happens beside the library and only the result comes back.
    with tempfile.TemporaryDirectory(dir=folder, prefix="recipe-") as tmp:
        tmp = pathlib.Path(tmp)
        shutil.copy(HERE / "write_skp.py", tmp)
        shutil.copy(model, tmp / "model.json")
        r = subprocess.run([python, "write_skp.py", "..", "model.json", "model.skp"], cwd=tmp, capture_output=True, text=True)
        print((r.stdout + r.stderr).strip())
        if r.returncode:
            raise SystemExit("SketchUp's library refused the model")
        shutil.copy(tmp / "model.skp", out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    write(*sys.argv[1:])
