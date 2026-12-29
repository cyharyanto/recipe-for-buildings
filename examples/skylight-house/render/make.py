#!/usr/bin/env python3
"""The pictures of the drawing set, bound to the design that they show.

  python3 render/make.py MODEL.json DESIGN ASSETS OUT [SHOT ...]       BLENDER_PYTHON names a Python that has the module bpy

ASSETS holds what assets.csv names; `../twin-house/render/fetch_assets.py` shows how such a folder is filled. When every shot is there, OUT/design.txt gets
the name of the design. sheets.py refuses pictures of another one.
"""

import concurrent.futures
import os
import pathlib
import subprocess
import sys

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
SHOTS = {
    "front": (3000, 220),
    "family": (1800, 200),
    "dining": (1800, 200),
    "guests": (1800, 200),
    "bedroom": (1800, 200),
    "garden": (1800, 200),
    "bath": (1800, 200),
    "upstairs": (1800, 200),
}


def main(model, design, assets, out, *only):
    out = pathlib.Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "design.txt").unlink(missing_ok=True)  # until the last one is made
    glb = out / "home.glb"
    subprocess.run([sys.executable, HERE.parents[2] / "skills/design-buildings/scripts/to_blender.py", model, glb], check=True)
    python = os.environ.get("BLENDER_PYTHON") or sys.exit("set BLENDER_PYTHON to a Python that has the module bpy")

    def shot(name):
        wide, samples = SHOTS[name]
        r = subprocess.run(
            [python, HERE / "scene.py", glb, assets, out / f"{name}.png", name, str(wide), str(samples)], capture_output=True, text=True, cwd=assets
        )
        if r.returncode or not (out / f"{name}.png").exists():
            raise SystemExit(f"{name}: {r.stdout[-400:]} {r.stderr[-400:]}")
        Image.open(out / f"{name}.png").convert("RGB").save(out / f"{name}.jpg", quality=92)
        print(name, flush=True)

    with concurrent.futures.ThreadPoolExecutor(2) as pool:  # one graphics card holds two
        list(pool.map(shot, only or SHOTS))
    subprocess.run([sys.executable, HERE / "poster.py", out / "front.png", pathlib.Path(assets) / "Jost.ttf", out / "cover.jpg"], check=True)
    if all((out / f"{n}.jpg").exists() for n in SHOTS):
        (out / "design.txt").write_text(design + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
