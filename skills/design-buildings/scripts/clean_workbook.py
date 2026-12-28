#!/usr/bin/env python3
"""Takes the names of people and computers out of a workbook before it is shared, and tells whether its formulas have been computed.

  python3 clean_workbook.py IN.xlsx OUT.xlsx

Excel writes who saved a file, and the folder it lay in. Neither belongs to a bill of quantities. A formula without a value means that the
file was never opened and saved in Excel or LibreOffice, and most viewers would show it empty.
"""

import re
import sys
import zipfile

import openpyxl

PERSON = re.compile(rb"<cp:lastModifiedBy>.*?</cp:lastModifiedBy>", re.S)
FOLDER = re.compile(rb"<mc:AlternateContent.*?</mc:AlternateContent>", re.S)


def clean(source, target):
    with zipfile.ZipFile(source) as a, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as b:
        for part in a.infolist():
            data = a.read(part.filename)
            if part.filename == "docProps/core.xml":
                data = PERSON.sub(b"", data)
            if part.filename == "xl/workbook.xml" and b"absPath" in data:
                data = FOLDER.sub(b"", data)
            b.writestr(part, data)


def not_computed(file):
    """Cells whose formula has no value, or an error."""
    formulas, values = openpyxl.load_workbook(file), openpyxl.load_workbook(file, data_only=True)
    for sheet in formulas:
        for row in sheet.iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    value = values[sheet.title][cell.coordinate].value
                    if value is None or str(value).startswith("#"):
                        yield f"{sheet.title} {cell.coordinate}: {value}"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    clean(*sys.argv[1:])
    bad = list(not_computed(sys.argv[2]))
    print("\n".join(bad[:20]) or "clean, and every formula has its value")
    raise SystemExit(bool(bad))
