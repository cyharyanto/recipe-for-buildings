#!/usr/bin/env python3
"""Checks of the quantities and costs, on the finished model and on the recalculated workbook.

  python3 quantity_checks.py MODEL.json FOLDER            builds the costs into FOLDER and checks them
  python3 quantity_checks.py MODEL.json FOLDER --planted  puts each fault in and shows that a check notices it

What must hold:
  whole      every part of the model is answered for by a rule
  once       nothing stands twice in the model, so nothing is bought twice
  again      a second way of counting agrees with the large quantities
  sourced    every price has a source, a date, a kind and a range
  kept       every counted item is planned for replacement or said to last
  traced     the workbook's quantities are sums over its takeoff, which holds what the model holds
  formulas   the workbook computes: no typed results, no errors after recalculation, the same figures as the reports

The workbook is recalculated by LibreOffice (soffice, or the docker image named in STREAM_LO_IMAGE, 'stream-costs-lo').
A check that cannot run is a failed check.
"""

import collections
import copy
import json
import os
import pathlib
import shutil
import subprocess
import sys

import clean_workbook
import costs
import openpyxl
import quantities as Q

IMAGE = os.environ.get("STREAM_LO_IMAGE", "stream-costs-lo")


def recalculate(xlsx):
    """The workbook as LibreOffice computes it, beside the original in recalc/"""
    xlsx = pathlib.Path(xlsx).resolve()
    out = xlsx.parent / "recalc"
    out.mkdir(exist_ok=True)
    (out / xlsx.name).unlink(missing_ok=True)
    args = ["--headless", "--convert-to", "xlsx", "--outdir"]
    if shutil.which("soffice"):
        cmd = ["soffice", f"-env:UserInstallation=file://{out}/profile", *args, str(out), str(xlsx)]
    elif shutil.which("docker"):
        cmd = ["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
               "-v", f"{xlsx.parent}:/w", IMAGE, "soffice", "-env:UserInstallation=file:///tmp/profile", *args, "/w/recalc", f"/w/{xlsx.name}"]  # fmt: skip
    else:
        return None
    got = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    return out / xlsx.name if (out / xlsx.name).exists() else print(got.stdout, got.stderr)


# ---------------------------------------------------------------- the checks: each returns its findings
def whole(c):
    return [f"not answered for: {u}" for u in c["take"].unknown[:10]] + ([f"... {len(c['take'].unknown)} in all"] if len(c["take"].unknown) > 10 else [])


def once(c):
    key = lambda p: (p["name"], p["material"], json.dumps(p["outline"]), json.dumps(p["vec"]), json.dumps(p["holes"]))
    parts = collections.Counter(key(p) for p in c["model"]["parts"] if not p.get("inst"))
    comps = collections.Counter(json.dumps({k: v for k, v in i.items() if k != "name"}, sort_keys=True) for i in c["model"]["instances"])
    out = [f"stands twice: {k[0]}" for k, n in parts.items() if n > 1]
    out += [f"two placed copies in one place: {json.loads(k)['comp']}" for k, n in comps.items() if n > 1]
    plants = collections.Counter(name.rsplit(",", 1)[0] for item, _, name, _ in c["take"].rows if item.startswith("plant_"))
    out += [f"two plants in one place: {k}" for k, n in plants.items() if n > 1]
    return out[:20]


def again(c):
    return [f"{item}: {mine:.1f} on the model, {other:.1f} by {how}" for item, mine, other, how, tol in c["second"] if abs(Q.difference(mine, other)) > tol]


def sourced(c):
    d, out = c["prices"], []
    for code, v in d["items"].items():
        rate, lo, hi, how, src = v[:5]
        s = d["sources"].get(src)
        if not s or not s[0] or len(s[1]) != 10 or how not in ("read", "derived", "assumed") or not lo <= 1 <= hi or rate <= 0:
            out.append(f"price of {code} lacks a source, date, kind or range")
        elif how != "assumed" and "http" not in s[0]:
            out.append(f"price of {code} says it was read, and names no page")
    out += [f"no price for {code}" for code in c["take"].total if code != "conc_pile" and code not in d["items"]]
    out += [f"a price for {code}, which is no item" for code in d["items"] if code not in Q.ITEMS]
    return out


def kept(c):
    return [f"no plan for 50 years and not said to last: {code}" for code in costs.unplanned(c["take"])]


def traced(c):
    wb = c["formulas"]
    sums = collections.Counter()
    for item, _, _, q in wb["Takeoff"].iter_rows(min_row=2, values_only=True):
        sums[item] += q
    out = [f"takeoff of {k}: {sums[k]:.3f} in the workbook, {v:.3f} on the model" for k, v in c["take"].total.items() if abs(sums[k] - v) > 0.001 + 1e-6 * v]
    listed = {row[1] for row in wb["BoQ"].iter_rows(min_row=2, values_only=True)}
    return out + [f"counted and not in the bill: {k}" for k in c["take"].total if k != "conc_pile" and k not in listed]


# where the workbook has to compute: sheet, columns, first row, last column of the row that says the row is one of those
COMPUTED = (("BoQ", "EFGHI", 2, "B"), ("Total", "BCD", 2, "B"), ("Second count", "BD", 2, "A"), ("Life 50", "CFGH", 2, "B"))


def formulas(c):
    out = []
    wb = c["formulas"]
    for sheet, cols, first, mark in COMPUTED:
        for row in range(first, wb[sheet].max_row + 1):
            if not wb[sheet][f"{mark}{row}"].value or (sheet == "Life 50" and wb[sheet][f"B{row}"].value == "item"):
                continue
            for col in cols:
                v = wb[sheet][f"{col}{row}"].value
                if v is not None and not (isinstance(v, str) and v.startswith("=")):
                    out.append(f"typed result in {sheet}!{col}{row}: {v}")
    if c["recalculated"] is None:
        return out + ["the workbook could not be recalculated: install LibreOffice, or build the docker image (see STREAM_LO_IMAGE)"]
    out += [f"no value or an error: {x}" for x in clean_workbook.not_computed(c["recalculated"])]
    values = openpyxl.load_workbook(c["recalculated"], data_only=True)
    for name, (sheet, cell) in c["cells"].items():
        v, want = values[sheet][cell].value, c["expected"][name]
        if not isinstance(v, (int, float)) or abs(v - want) > max(1.0, abs(want) * 0.001):
            out.append(f"{name}: workbook {v}, reports {want:.0f} ({sheet}!{cell})")
    return out[:20]


CHECKS = (whole, once, again, sourced, kept, traced, formulas)


def context(model, folder, lines=None):
    lines = lines or Q.drawn_polylines()
    r = costs.build(model, folder, lines)
    xlsx = pathlib.Path(folder) / "stream-house-costs.xlsx"
    done = recalculate(xlsx)
    return dict(model=model, take=r["take"], second=r["second"], prices=r["prices"], polylines=lines, xlsx=xlsx, cells=r["cells"],
                expected=costs.expected(r), recalculated=done, formulas=openpyxl.load_workbook(xlsx))  # fmt: skip


# ---------------------------------------------------------------- planted faults: (what, check that has to notice it, how it is put in)
def on_model(change):
    def put(c):
        model = copy.deepcopy(c["model"])
        change(model)
        t = Q.take(model)
        return {**c, "model": model, "take": t, "second": Q.second_counts(t, model, c["polylines"])}

    return put


def pick(model, start, n=1):
    got = [p for p in model["parts"] if p["name"].startswith(start)]
    if len(got) < n:
        raise SystemExit(f"quantity_checks.py: the fault needs {n} parts named '{start}', the model has {len(got)}: set the fault anew")
    return got


def drop(start, share):
    def change(model):
        got = pick(model, start)
        gone = {id(p) for p in got[: max(1, int(len(got) * share))]}
        model["parts"] = [p for p in model["parts"] if id(p) not in gone]

    return on_model(change)


def twice(start):
    return on_model(lambda m: m["parts"].append(copy.deepcopy(pick(m, start)[0])))


def layer_twice(model):
    """A second plate of paving over the drive, under another name: no two parts are the same, and the ground is paid for twice"""
    p = copy.deepcopy(pick(model, "Drive")[0])
    p["name"] = "Way laid over the drive"
    p["vec"] = [p["vec"][0], p["vec"][1], p["vec"][2] + 0.01]
    model["parts"].append(p)


def unknown(model):
    p = copy.deepcopy(next(p for p in model["parts"] if not p.get("inst")))
    p["name"] = "Thing that nobody priced"
    p["tag"] = "09 Things"  # a layer priced by name; in ground, walls and frame the material prices a part
    model["parts"].append(p)


def plant_twice(c):
    t = copy.copy(c["take"])
    t.rows = t.rows + [next(r for r in t.rows if r[0].startswith("plant_"))]
    return {**c, "take": t}


def no_source(c):
    d = copy.deepcopy(c["prices"])
    d["items"]["roof_sheet"][4] = "nowhere"
    return {**c, "prices": d}


def forgotten(c):
    costs.LASTING.discard("boulder")
    return c


def spoil(sheet, cell, value, recalc=False):
    def put(c):
        wb = openpyxl.load_workbook(c["xlsx"])
        wb[sheet][cell] = value
        folder = c["xlsx"].parent / "planted"
        folder.mkdir(exist_ok=True)
        path = folder / c["xlsx"].name
        wb.save(path)
        return {**c, "formulas": openpyxl.load_workbook(path), "xlsx": path, "recalculated": recalculate(path) if recalc else c["recalculated"]}

    return put


FAULTS = (
    ("a part that no rule knows", whole, on_model(unknown)),
    ("a pile drawn twice", once, twice("Concrete pile")),
    ("a tenth of the piles lost", again, drop("Concrete pile", 0.10)),
    ("a second layer of paving over the drive", again, on_model(layer_twice)),
    ("a fifth of the cold water pipes lost", again, drop("C ", 0.20)),
    ("a plant counted twice", once, plant_twice),
    ("a price without a source", sourced, no_source),
    ("an item with no plan for 50 years", kept, forgotten),
    ("a quantity typed into the bill", formulas, spoil("BoQ", "E2", 12.0)),
    ("a row of the takeoff lost", traced, spoil("Takeoff", "D2", 0)),
    ("a formula that fails", formulas, spoil("Total", "B2", "=1/0", recalc=True)),
)


def main(model_file, folder, planted=False):
    model = json.loads(pathlib.Path(model_file).read_text(encoding="utf-8"))
    pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
    c = context(model, folder)
    lines, failed = [], 0
    if not planted:
        for check in CHECKS:
            found = check(c)
            failed += bool(found)
            lines.append(f"{check.__name__.upper()}: {len(found)} faults")
            lines += [f"   {x}" for x in found]
        lines.append(f"=> {failed} faults in {len(CHECKS)} groups of checks of quantities and costs")
    else:
        for what, check, put in FAULTS:
            before = set(check(c))
            lasting = set(costs.LASTING)
            after = set(check(put(c)))
            costs.LASTING.clear(), costs.LASTING.update(lasting)
            new = after - before
            failed += not new
            lines.append(f"{'noticed' if new else 'NOT NOTICED'}: {what} ({check.__name__}){': ' + sorted(new)[0][:110] if new else ''}")
        lines.append(f"=> {len(FAULTS) - failed} of {len(FAULTS)} planted faults noticed")
    text = "\n".join(lines) + "\n"
    report = pathlib.Path(folder, "reports", "quantity-checks-planted.txt" if planted else "quantity-checks.txt")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(text)
    print(text)
    return failed


if __name__ == "__main__":
    sys.exit(bool(main(sys.argv[1], sys.argv[2], "--planted" in sys.argv)))
