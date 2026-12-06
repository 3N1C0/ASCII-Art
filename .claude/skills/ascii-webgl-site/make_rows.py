# make_rows.py: python make_rows.py data/photo.jpg > rows.js
# Prints GLYPHS, ROWS (characters) and COLORS (one 6-hex-digit RGB per cell, per row).
import json, sys
from PIL import Image, ImageEnhance, ImageOps

COLS, CELL_ASPECT, LIGHT_CUTOFF = 250, 1.2, 0.85
SATURATION = 1.3          # >1 boosts colour so cells read as vivid; 1 = original
GLYPHS = "@%#*+=-:."

src = Image.open(sys.argv[1]).convert("RGB")
rows_n = round(COLS * src.height / src.width / CELL_ASPECT)

# Luminance grid decides the glyph.
gray = ImageOps.autocontrast(src.convert("L").resize((COLS, rows_n), Image.LANCZOS))
# Colour grid: box-averaged so each cell gets the mean colour of its area.
rgb = ImageEnhance.Color(src).enhance(SATURATION).resize((COLS, rows_n), Image.BOX)

rows, colors = [], []
for y in range(rows_n):
    line, hexes = [], []
    for x in range(COLS):
        v = gray.getpixel((x, y)) / 255
        if v >= LIGHT_CUTOFF:
            line.append(" ")
        else:
            line.append(GLYPHS[min(int(v / LIGHT_CUTOFF * len(GLYPHS)), len(GLYPHS) - 1)])
        hexes.append("%02x%02x%02x" % rgb.getpixel((x, y)))
    rows.append("".join(line))
    colors.append("".join(hexes))
print(f'const GLYPHS = "{GLYPHS}";')
print("const ROWS = " + json.dumps(rows) + ";")
print("const COLORS = " + json.dumps(colors) + ";")
