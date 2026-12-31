#!/usr/bin/env python3
"""Develops a picture as a careful print would: light that spills a little, corners a little darker, fine grain.

python3 develop.py RAW.png OUT.png
"""

import sys

import numpy as np
from PIL import Image, ImageFilter


def grade(path, out, warm=0.0, grain_=0.012, bloom=0.10, vignette=0.16):
    """What a lens and a careful print add: light that spills a little, corners a little darker, fine grain"""
    i = Image.open(path).convert("RGB")
    a = np.asarray(i, np.float32) / 255
    h, w, _ = a.shape
    glow = Image.fromarray((np.clip(a - 0.72, 0, 1) / 0.28 * 255).astype(np.uint8))
    for r, k in ((w / 260, 0.6), (w / 60, 0.4)):
        a = 1 - (1 - a) * (1 - bloom * k * np.asarray(glow.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255)
    y, x = np.mgrid[-1 : 1 : h * 1j, -1 : 1 : w * 1j]
    a *= (1 - vignette * np.clip((x * x + y * y) / 2, 0, 1) ** 1.3)[..., None]
    l = a.mean(2, keepdims=True)
    a = l + (a - l) * 1.10  # a little more colour than the camera gives
    a = np.clip(a, 0, 1)
    a = a + 0.10 * (a - 0.42) * 4 * a * (1 - a) * 1.6  # deeper shadows and clearer lights
    a = a * np.array([1.018, 1.004, 0.972]) + (l - 0.5) * np.array([0.020, 0.004, -0.024]) * (1 + warm)  # warm lights, cool shadows
    noise = np.random.default_rng(1).normal(0, grain_, (h, w, 1)) * (0.4 + 1.2 * l * (1 - l) * 2)
    Image.fromarray((np.clip(a + noise, 0, 1) * 255 + 0.5).astype(np.uint8)).save(out)


if __name__ == "__main__":
    grade(*sys.argv[1:3])
