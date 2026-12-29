#!/usr/bin/env python3
"""Pictures out of the saved model: python3 pictures.py MODEL FOLDER. Nothing is painted; what is not in the model is not in the picture."""

import os
import sys

import layers as ly
import pyvista as pv
import read_model

VIEWS = {  # name: eye, target, angle, layers that are left out
    "street": ((2.2, -9.5, 2.3), (6.4, 6.0, 3.1), 46, (*ly.ONLY_AFTER,)),
    "garden": ((9.8, 14.6, 1.9), (3.5, 11.0, 1.7), 78, (*ly.ONLY_AFTER, *ly.numbers(ly.SITE))),
    "inside": ((6.9, 4.9, 1.65), (6.3, 13.0, 1.25), 74, (*ly.ONLY_AFTER, *ly.numbers(ly.SITE))),
    "family": ((6.7, 8.1, 1.65), (11.5, 8.6, 1.0), 78, (*ly.ONLY_AFTER, *ly.numbers(ly.SITE))),
}


def main(model, folder):
    solids = read_model.load(model).solids
    pv.OFF_SCREEN = True
    os.makedirs(folder, exist_ok=True)
    for name, (eye, target, angle, hide) in VIEWS.items():
        p = pv.Plotter(off_screen=True, window_size=(1800, 1100), lighting="three lights")
        p.set_background("#cfe0ea", top="#f3f7f9")
        for s in solids:
            if s.tag[:2] in hide or s.name.startswith("Seberang"):  # the house across the street would stand before the eye
                continue
            c = s.look["pbrMetallicRoughness"]["baseColorFactor"]
            p.add_mesh(pv.wrap(s.mesh), color=[q ** (1 / 2.2) for q in c[:3]], opacity=c[3], ambient=0.38, diffuse=0.66, specular=0.05)
        p.camera.position, p.camera.focal_point, p.camera.up, p.camera.view_angle = eye, target, (0, 0, 1), angle
        p.camera.clipping_range = (0.05, 150)
        p.enable_anti_aliasing("ssaa")
        p.enable_ssao(radius=0.6)
        p.screenshot(f"{folder}/{name}.png")
        p.close()
        print(name)


if __name__ == "__main__":
    main(*sys.argv[1:3])
