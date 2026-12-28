"""Headline and the 'Illustrated' note on the render."""

import sys
from PIL import Image, ImageDraw, ImageFont

src, font, out = sys.argv[1:4]
im = Image.open(src).convert("RGB")
W, H = im.size
k = W / 3000
M = int(150 * k)


def f(size, w):
    t = ImageFont.truetype(font, int(size * k))
    t.set_variation_by_axes([w])
    return t


sh = Image.new("L", (W, H), 0)
d = ImageDraw.Draw(sh)  # soft shade behind the two text areas
for y in range(H):
    a = max(0, 1 - y / (H * 0.30)) * 70 + max(0, (y - H * 0.86) / (H * 0.14)) * 120
    d.line([(0, y), (W, y)], fill=int(min(255, a)))
im = Image.composite(Image.new("RGB", (W, H), (24, 32, 40)), im, sh)
d = ImageDraw.Draw(im)
d.text((M, int(120 * k)), "A home for your family,\nacross generations.", font=f(128, 400), fill="white", spacing=int(18 * k))
n = f(40, 400)
t = "Illustrated. Artist's impression of one example facade (Japandi). Facade, planting and finishes are customer options, not part of the base building."
assert d.textlength(t, font=n) < W - 2 * M, "note too wide"
d.text((M, H - int(95 * k)), t, font=n, fill="white")
im.save(out, quality=94)
print(im.size)
