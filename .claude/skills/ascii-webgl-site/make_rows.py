# make_rows.py: python make_rows.py data/photo.jpg > rows.js
import json, sys
from PIL import Image, ImageOps

COLS, CELL_ASPECT, LIGHT_CUTOFF = 250, 1.2, 0.85
GLYPHS = "@%#*+=-:."

img = Image.open(sys.argv[1]).convert("L")
rows_n = round(COLS * img.height / img.width / CELL_ASPECT)
img = ImageOps.autocontrast(img.resize((COLS, rows_n), Image.LANCZOS))
rows = []
for y in range(rows_n):
    line = []
    for x in range(COLS):
        v = img.getpixel((x, y)) / 255
        if v >= LIGHT_CUTOFF:
            line.append(" ")
        else:
            line.append(GLYPHS[min(int(v / LIGHT_CUTOFF * len(GLYPHS)), len(GLYPHS) - 1)])
    rows.append("".join(line))
print(f'const GLYPHS = "{GLYPHS}";')
print("const ROWS = " + json.dumps(rows) + ";")
