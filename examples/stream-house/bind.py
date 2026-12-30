#!/usr/bin/env python3
"""One PDF of all sheets, drawn from one design.   python3 bind.py FOLDER OUT.pdf [PICTURES]

FOLDER holds what the programs wrote for the design (adults.json and so on). Every trade draws its own sheets and asks them its own questions.
PICTURES is the folder of the pictures that render/book.json asks for: with them the book opens with a cover and a walk through the home.
They run one after the other, each in a process of its own: a sheet holds a picture of the model, and all of them together fill a computer.
The plans come first in the book and are drawn last, because their list of sheets names the others.

It stops when a trade finds a fault in its sheets, when two sheets have one number, or when the design changed while they were drawn.
"""

import hashlib
import json
import os
import pathlib
import runpy
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
TRADES = (  # program, what it is called in the list of sheets
    ("sheets_structure.py", "Structure"),
    ("sheets_wet.py", "Water, waste, stream and pool"),
    ("sheets_dry.py", "Power, light, data and cooling"),
    ("sheets_cost.py", "Quantities and costs"),
)
LIST = "SHEETS_OF_THE_TRADES"  # where draw.py finds what the trades drew
FIRST = "FIRST_PAGES"  # and which pages with pictures come before its own


def design(folder):
    """The mark of everything that a sheet is drawn from"""
    mark = hashlib.sha256()
    for f in sorted([folder / "adults.json", *HERE.glob("*.py"), *HERE.glob("*.json"), *(HERE / "structure").glob("*.py")]):
        mark.update(f.read_bytes())
    return mark.hexdigest()[:12]


def draw_one(program, *arguments):
    """In its own process: draw as the program does by itself, and tell which sheets there are"""
    sys.argv = [program, *arguments[:-1]]
    try:
        runpy.run_path(str(HERE / program), run_name="__main__")
        status = 0
    except SystemExit as end:
        status = end.code or 0
    import sheet

    pathlib.Path(arguments[-1]).write_text(json.dumps([[q.no, q.title] for q in sheet.SHEETS]), encoding="utf-8")
    return status


def main(folder, out, pictures=None):
    from pypdf import PdfWriter

    folder, out = pathlib.Path(folder).resolve(), pathlib.Path(out).resolve()
    parts = folder / "sheets"
    parts.mkdir(exist_ok=True)
    before, bad, book, listed = design(folder), [], [], []

    def part(program, source, *more, **environment):
        pdf, names = parts / f"{pathlib.Path(program).stem}.pdf", parts / f"{pathlib.Path(program).stem}.json"
        for old in (pdf, names):
            old.unlink(missing_ok=True)
        got = subprocess.run(
            [sys.executable, __file__, "--one", program, str(source), str(pdf), *more, str(names)],
            cwd=HERE, env=dict(os.environ, **environment), capture_output=True, text=True,
        )  # fmt: skip
        said = (got.stdout + got.stderr).strip()
        (parts / f"{pathlib.Path(program).stem}.txt").write_text(said + "\n", encoding="utf-8")
        if not (pdf.exists() and names.exists()):
            raise SystemExit(f"{program} drew nothing. What it said is in {parts}:\n" + "\n".join(said.splitlines()[-6:]))
        if got.returncode:
            bad.append(f"{program}: {said.splitlines()[-1]}")
        sheets = json.loads(names.read_text(encoding="utf-8"))
        print(f"{len(sheets):4} sheets  {program}{'  WITH FAULTS' if got.returncode else ''}", flush=True)
        return pdf, sheets

    for program, called in TRADES:
        pdf, sheets = part(program, folder / "adults.json")
        book.append(pdf)
        listed.append([called, [no for no, _title in sheets]])
    trades = parts / "trades.json"
    trades.write_text(json.dumps(listed), encoding="utf-8")
    opening, pages, told = [], [], {}
    if pictures:
        pdf, pages = part("sheets_book.py", pathlib.Path(pictures).resolve())
        opening, told = [pdf], {FIRST: str(parts / "sheets_book.json")}
    first, plans = part("draw.py", folder, **{LIST: str(trades)}, **told)
    numbers = [no for no, _title in (*pages, *plans)] + [no for _called, nos in listed for no in nos]
    bad += [f"two sheets are called {no}" for no in sorted({n for n in numbers if numbers.count(n) > 1})]
    if design(folder) != before:
        raise SystemExit("The design changed while its sheets were drawn. Nothing is bound: draw them from a copy that rests.")
    writer = PdfWriter()
    names = (*["A walk through the home"] * len(opening), "Plans, garden and details", *(called for _program, called in TRADES))
    for name, pdf in zip(names, (*opening, first, *book), strict=True):
        writer.append(str(pdf), outline_item=name)
    writer.add_metadata({"/Title": "The stream house, a first design. Not for construction"})
    writer.write(str(out))
    if len(writer.pages) != len(numbers):
        bad.append(f"{len(numbers)} sheets were drawn and {len(writer.pages)} are bound")
    print(*bad, sep="\n")
    print(f"=> {len(writer.pages)} sheets in {out.name}, design {before}, {len(bad)} faults")
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1] == "--one":
        sys.exit(draw_one(*sys.argv[2:]))
    sys.exit(main(*sys.argv[1:]))
