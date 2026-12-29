"""The headline and the note on the cover: python3 poster.py PICTURE FONT OUT.jpg"""

import sys

from PIL import Image, ImageDraw, ImageFont

src, font, out = sys.argv[1:4]
im = Image.open(src).convert("RGB")
W, H = im.size
k = W / 3000
M = int(170 * k)


def f(size):
    t = ImageFont.truetype(font, int(size * k))
    t.set_variation_by_axes([400])
    return t


shade = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(shade)
for y in range(H):
    d.line([(0, y), (W, y)], fill=int(min(255, max(0, 1 - y / (H * 0.30)) * 85 + max(0, (y - H * 0.86) / (H * 0.14)) * 120)))
im = Image.composite(Image.new("RGB", (W, H), (24, 32, 40)), im, shade)
d = ImageDraw.Draw(im)
d.multiline_text(
    (W - M, int(120 * k)), "A home for your family,\nacross generations.", font=f(118), fill="white", spacing=int(16 * k), anchor="ra", align="right"
)  # in the sky beside the roof
note = "Ilustrasi dari model yang sama. Tampilan, tanaman, dan bahan adalah satu contoh, bukan bagian bangunan dasar."
n = f(38)
assert d.textlength(note, font=n) < W - 2 * M, "the note is too wide"
d.text((M, H - int(92 * k)), note, font=n, fill="white")
im.save(out, quality=93)
