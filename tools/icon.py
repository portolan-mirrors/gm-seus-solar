#!/usr/bin/env python3
"""Draw the catalog icon as a 64 px PNG: rows of solar panels under a sun.

No publisher logo (Michigan State University's marks are theirs). stac-js
rejects SVG icons, hence PNG.

    python3 tools/icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "catalog" / "_assets" / "icon.png"
S = 256  # drawn at 4x, saved at 64 px
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=48, fill=255)
img.paste(Image.new("RGBA", (S, S), "#eef5ea"), (0, 0), mask)
d = ImageDraw.Draw(img)
d.ellipse([(168, 22), (228, 82)], fill="#f9a825")                  # sun
for i, y in enumerate((104, 150, 196)):                            # three panel rows
    x0 = 28 + 6 * i
    d.polygon([(x0 + 18, y), (x0 + 190, y), (x0 + 172, y + 34), (x0, y + 34)],
              fill="#1f4e79", outline="#0d2a45")
    for k in range(1, 4):                                          # cell dividers
        xa = x0 + 18 + 43 * k
        d.line([(xa, y), (xa - 18, y + 34)], fill="#7fa7d1", width=3)
img.resize((64, 64), Image.LANCZOS).save(OUT)
print(OUT)
