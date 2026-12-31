#!/usr/bin/env python3
"""The first pages of the drawings: a cover, and a walk from the street to the sea in pictures.   python3 sheets_book.py PICTURES OUT.pdf

PICTURES is the folder with what render/scene.py made of render/book.json: every picture named there, from the model that is drawn. Each page carries
one, two or four of them and one line of text. What a page says stands in render/book.json as well. A picture that is missing stops the run.
BOOK_DONE may name a file that whoever makes the pictures writes when the last one is there: then this waits for it.
The typeface is Jost by Owen Earl when BOOK_FONT names its file, or else the one of the drawings.
"""

import io
import json
import os
import pathlib
import sys
import time
import types

import matplotlib.pyplot as plt
import plan as P
import sheet
from matplotlib.font_manager import FontProperties
from PIL import Image
from pypdf import PdfReader, PdfWriter
from shapely.geometry import box
from shapely.ops import unary_union

HERE = pathlib.Path(__file__).resolve().parent
WIDE, HIGH, BAND, GAP = 420, 297, 28.2, 3.0  # A3; the band below the pictures, for the words; between two pictures
DPI = 200
WALLS = unary_union([box(w.a, w.lo, w.b, w.lo + w.t) if w.way == "x" else box(w.lo, w.a, w.lo + w.t, w.b) for w in P.WALLS])
PAPER, INK, GREY = (247, 244, 238), "#2c2a27", "#8a857c"
NOTE = "Rendered from the model that these drawings are cut from. Furniture and light are one example; books, towels, food and toys are in the pictures only. Draft, not for construction."


def font(size):
    file = os.environ.get("BOOK_FONT")
    return FontProperties(fname=file, size=size) if file and pathlib.Path(file).exists() else FontProperties(family="DejaVu Sans", size=size * 0.86)


def px(v):
    return round(v / 25.4 * DPI)


def filled(file, wide, high):
    """The picture, cut to this shape from its middle"""
    im = Image.open(file).convert("RGB")
    k = max(px(wide) / im.width, px(high) / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - px(wide)) // 2, (im.height - px(high)) // 2
    return im.crop((x, y, x + px(wide), y + px(high)))


def page(pictures, words, dusk=0):
    """dusk: so many mm at the foot get darker, for light words on them. One page: [(file, left, top, wide, high)] in mm from the upper left, and words(ax) in mm from the lower left, which stay text"""
    ground = Image.new("RGB", (px(WIDE), px(HIGH)), PAPER)
    for file, x, y, w, h in pictures:
        ground.paste(filled(file, w, h), (px(x), px(y)))
    if dusk:
        foot = Image.linear_gradient("L").resize((px(WIDE), px(dusk))).point(lambda v: round(v * 0.62))
        ground.paste((22, 20, 16), (0, px(HIGH) - px(dusk)), foot)
    under, over = io.BytesIO(), io.BytesIO()
    ground.save(under, "PDF", resolution=DPI, quality=90)
    fig = plt.figure(figsize=(WIDE / 25.4, HIGH / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WIDE), ax.set_ylim(0, HIGH), ax.axis("off")
    words(ax)
    fig.savefig(over, format="pdf", transparent=True)
    plt.close(fig)
    made = PdfReader(under).pages[0]
    made.merge_page(PdfReader(over).pages[0])
    return made


def cover(asked, folder):
    q = asked["cover"]
    inside = sum(box(x0, y0, x1, y1).difference(WALLS).area for n, (x0, x1, y0, y1, _z) in P.ROOMS.items() if n not in ("Dining, half outside", "Balcony"))
    plot = json.loads((HERE / "project.json").read_text(encoding="utf-8"))["plot"]["size"]["value"]

    def words(ax):
        x, y = q["words_at"]
        ax.text(x, y, "The stream house", fontproperties=font(58), color=q["tone"], va="baseline")
        ax.text(x + 0.8, y - 13, "A home by the sea for several generations", fontproperties=font(19), color=q["tone"], va="baseline")
        small = f"{plot[0]:.0f} x {plot[1]:.0f} m of land, {inside:.0f} m² of rooms, a stream from the gate to the pond"
        ax.text(16, 14, small, fontproperties=font(11), color=q["tone_below"], va="baseline")
        said = "First design. Draft, not for construction, not checked by an engineer"
        ax.text(WIDE - 16, 14, said, fontproperties=font(11), color=q["tone_below"], ha="right", va="baseline")

    return page([(folder / f"{q['picture']}.png", 0, 0, WIDE, HIGH)], words, dusk=52)


def inner(q, folder):
    high, half = HIGH - BAND, (WIDE - GAP) / 2
    n = len(q["pictures"])
    low = (high - GAP) / 2
    where = {1: [(0, 0, WIDE, high)], 2: [(0, 0, half, high), (half + GAP, 0, half, high)]}.get(n) or [
        (x, y, half, low) for y in (0, low + GAP) for x in (0, half + GAP)
    ]

    def words(ax):
        ax.text(16, 14.6, q["title"], fontproperties=font(23), color=INK, va="baseline")
        ax.text(16, 6.6, q["line"], fontproperties=font(12.5), color=INK, va="baseline")
        ax.text(WIDE - 16, 14.6, q["no"], fontproperties=font(12.5), color=GREY, ha="right", va="baseline")
        ax.text(WIDE - 16, 6.6, NOTE, fontproperties=font(8), color=GREY, ha="right", va="baseline")

    return page([(folder / f"{name}.png", *at) for name, at in zip(q["pictures"], where, strict=True)], words)


def main(folder, out):
    folder, asked = pathlib.Path(folder), json.loads((HERE / "render/book.json").read_text(encoding="utf-8"))
    while (done := os.environ.get("BOOK_DONE")) and not pathlib.Path(done).exists():
        time.sleep(3)
    needed = [asked["cover"]["picture"], *(name for q in asked["pages"] for name in q["pictures"])]
    if missing := [name for name in needed if not (folder / f"{name}.png").exists()]:
        raise SystemExit(f"{folder} lacks {', '.join(missing)}. Make them with render/scene.py, see render/book.json")
    writer = PdfWriter()
    writer.add_page(cover(asked, folder))
    sheet.SHEETS.append(types.SimpleNamespace(no="G-00", title="Cover"))
    for q in asked["pages"]:
        writer.add_page(inner(q, folder))
        sheet.SHEETS.append(types.SimpleNamespace(no=q["no"], title=q["title"]))
    writer.write(out)
    print(f"=> {len(writer.pages)} pages with {len(needed)} pictures")


if __name__ == "__main__":
    main(*sys.argv[1:3])
