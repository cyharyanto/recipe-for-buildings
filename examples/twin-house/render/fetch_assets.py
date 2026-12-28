#!/usr/bin/env python3
"""Downloads what assets.csv names into a folder: models, textures and the sky from Poly Haven (CC0), and the font of the headline.

  python3 fetch_assets.py FOLDER

Powered by Poly Haven (https://polyhaven.com). Files that are already there are kept. About 1 GB.
"""

import concurrent.futures
import csv
import json
import os
import pathlib
import sys
import urllib.request

AGENT = {"User-Agent": "recipe-for-buildings/0.0"}  # names the tool, and tells nothing about a person
FONT = "https://github.com/google/fonts/raw/main/ofl/jost/Jost%5Bwght%5D.ttf"
MAPS = (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"))


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=180) as r:
        return r.read()


def wanted(row):
    """[(url, path below the folder)] for one line of assets.csv."""
    name, size = row["name"], row["size"]
    if row["kind"] == "font":
        return [(FONT, "Jost.ttf")]
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    if row["kind"] == "sky":
        return [(files["hdri"][size]["hdr"]["url"], f"tex/{name}.hdr")]
    if row["kind"] == "texture":
        out = []
        for key, short in MAPS:
            f = files[key][size]
            f = f.get("jpg") or f.get("png")
            out.append((f["url"], f"tex/{name}_{short}{os.path.splitext(f['url'])[1]}"))
        return out
    f = files["blend"].get(size) or files["blend"][sorted(files["blend"])[0]]
    f = f["blend"]
    return [(f["url"], f"assets/{name}/{name}.blend")] + [(i["url"], f"assets/{name}/{p}") for p, i in f.get("include", {}).items()]


def save(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        part.write_bytes(get(url))
        part.rename(path)
    return path.stat().st_size


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    folder = pathlib.Path(sys.argv[1]).resolve()
    with open(pathlib.Path(__file__).with_name("assets.csv"), encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        jobs = [j for js in pool.map(wanted, rows) for j in js]
        for _, p in jobs:
            if folder not in (folder / p).resolve().parents:
                raise SystemExit(f"refused: {p} leads out of the folder")
        total = sum(pool.map(lambda j: save(j[0], folder / j[1]), jobs))
    print(len(jobs), "files,", total >> 20, "MB in", folder)
