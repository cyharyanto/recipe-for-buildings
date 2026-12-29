#!/usr/bin/env python3
"""The files that go out, against the design and against each other: python3 compare_files.py MODEL.json BARS.json FOLDER DESIGN

Each file is opened as somebody else would open it. The SketchUp files are read by a program that did not write them.
"""

import collections
import json
import re
import subprocess
import sys

import numpy as np
import openpyxl
import quantities
import read_model


def volumes(path):
    out = collections.defaultdict(list)
    for s in read_model.load(path).solids:
        out[s.group, s.name].append((float(s.mesh.volume), *map(float, np.round(s.mesh.bounds.ravel(), 4))))
    return out


def differ(a, b):
    """Solids that one file has and the other has not, or has elsewhere"""
    bad = [f"{k} is in one file only" for k in set(a) ^ set(b)]
    for k in set(a) & set(b):
        p, q = sorted(a[k]), sorted(b[k])
        if len(p) != len(q) or not np.allclose(p, q, atol=1.2e-3, rtol=2e-3):
            bad.append(f"{k} differs")
    return bad


def main(model, bars, folder, design):
    bad = []
    for data, skp in ((model, "skylight-house.skp"), (bars, "skylight-house-structure.skp")):
        a, b = volumes(data), volumes(f"{folder}/{skp}")
        found = differ(a, b)
        bad += found[:20]
        print(f"{skp}: {sum(map(len, b.values()))} solids, {len(found)} differ from the design")
    text = subprocess.run(["pdftotext", "-layout", f"{folder}/drawings.pdf", "-"], capture_output=True, text=True).stdout
    pages = text.count("\f")
    marks = len(re.findall(design, text))
    if marks < pages:
        bad.append(f"only {marks} of {pages} drawings carry the mark of design {design}")
    table = quantities.bar_table()
    kg = sum(v[2] for v in table.values())
    now, _ = quantities.take()
    for what, value in (("steel of one half", f"{kg:.0f}"), ("steel of both", f"{2 * kg:.0f}"), ("concrete of both", f"{now['beton']:.1f}")):
        if value not in text:
            bad.append(f"the drawings do not show {what}, {value}")
    wb = openpyxl.load_workbook(f"{folder}/quantities.xlsx")
    if design not in wb["RAB"]["A3"].value:
        bad.append("the workbook is of another design")
    rab = {r[0].value: r[2].value for r in wb["RAB"].iter_rows(min_row=6) if r[0].value}
    skp = read_model.load(f"{folder}/skylight-house.skp").solids
    concrete = sum(s.mesh.volume for s in skp if s.tag.startswith("03"))
    if abs(rab["beton"] - concrete) > 0.05:
        bad.append(f"the workbook has {rab['beton']} m3 of concrete, and the SketchUp file {concrete:.2f}")
    steel = {q["name"].rsplit(" ", 1)[0]: 0 for q in json.load(open(bars, encoding="utf-8"))["parts"] if q["material"] == "Baja"}
    rows = [r for r in wb["Besi"].iter_rows(min_row=6, values_only=True) if r[2]]
    if sum(r[3] for r in rows) != sum(v[0] for v in table.values()):
        bad.append("the workbook lists another number of bars than the design has")
    print(f"drawings: {pages} sheets, all with the mark {design}" if marks >= pages else "drawings: marks are missing")
    print(f"workbook: concrete {rab['beton']} m3, in the SketchUp file {concrete:.2f}; {sum(r[3] for r in rows)} bars in a half; {len(steel)} kinds of members")
    print(*bad, sep="\n")
    print("=> model, SketchUp files, drawings and workbook agree" if not bad else f"=> {len(bad)} disagreements")
    return bool(bad)


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:5]))
