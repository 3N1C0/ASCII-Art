---
name: ascii-webgl-site
description: Build a single-file website that shows an image as ASCII characters which move in WebGL2 (per-character particles with spring physics, drift, and pointer repulsion). Use when asked to make an ASCII art website, a WebGL/canvas text-particle page, or to add motion or interactivity to an ASCII image. Reference implementation: index.html in this repo.
---

# ASCII WebGL website

Produce one self-contained `index.html`: an image rendered as a grid of ASCII glyphs, each glyph an independent particle that springs to its home cell, drifts, and reacts to the pointer. No build step, no dependencies, no external assets. The repo's `index.html` is the working reference; copy its structure.

## 1. Pipeline (image -> grid -> page)

1. **Load** the source image (JPG/PNG in `data/`).
2. **Grayscale and downsample** to a character grid:
   - `COLS` = 250 (columns; more = finer detail and more particles).
   - Rows = `round(COLS * img_h / img_w / CELL_ASPECT)` with `CELL_ASPECT = 1.2`. The 1.2 matches the glyph cell's height-to-width ratio, so the picture is not stretched.
   - Apply `autocontrast` before mapping.
3. **Map luminance to glyphs.** Dark pixels get dense glyphs, light pixels get sparse glyphs, and the lightest pixels become a space:
   - `GLYPHS = "@%#*+=-:."` (dense to sparse). Index = `floor(v / LIGHT_CUTOFF * len(GLYPHS))`, where `v` is 0 (black) to 1 (white).
   - `LIGHT_CUTOFF` around 0.85: anything lighter becomes `" "`.
   - For a dark page background, invert the mapping and use light glyphs.
4. **Emit** `const ROWS = [...]` (strings of equal length) and `const GLYPHS = "..."` into the script. Spaces are never drawn and never become particles.
5. **Colour (optional):** emit `const COLORS = [...]`, one string per row with 6 hex digits per cell (box-averaged RGB from the same grid, saturation boosted ~1.3). In the page, add a per-instance `vec3 a_col` attribute (uploaded once, `vertexAttribDivisor` 1), pass it to the fragment shader, and output `vec4(v_col, a)` instead of black. `make_rows.py` already prints this line.

Generator: `make_rows.py` in this skill folder (Pillow only). Run `python3 .claude/skills/ascii-webgl-site/make_rows.py data/photo.jpg > rows.js`. Its logic:

```python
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
```

Paste the output into the `<script>` tag. The existing site embeds the grid inline so it works from GitHub Pages without fetching files.

## 2. Page skeleton

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Title</title>
<style>
  html, body { margin: 0; height: 100%; background: #fff; overflow: hidden; }
  canvas { display: block; width: 100vw; height: 100vh; cursor: crosshair; touch-action: none; }
  #msg { position: fixed; inset: 0; display: none; place-items: center; font: 14px system-ui, sans-serif; color: #444; }
</style>
</head>
<body>
<canvas id="c"></canvas>
<div id="msg">WebGL2 is not available in this browser.</div>
<script>
// 1. data: GLYPHS and ROWS (generated)
// 2. WebGL2 setup, atlas, shaders
// 3. particles, layout, pointer, simulation, frame loop
</script>
</body>
</html>
```

## 3. WebGL2 rendering (one instanced draw call)

- **Context:** `canvas.getContext("webgl2", { antialias: true, premultipliedAlpha: false })`. If it returns null, show `#msg` and stop.
- **Glyph atlas:** draw each glyph once with a 2D canvas (`G = 64` px per cell, bold monospace, centered), then upload it as one texture (`texImage2D` with the canvas). Use `LINEAR` filtering and `CLAMP_TO_EDGE`. Build it after the GL context exists.
- **Geometry:** one shared quad (4 corners, `TRIANGLE_STRIP`, corners at -0.5..0.5). Per-particle instance data is `vec4(x, y, glyphIndex, rotation)`, bound with `vertexAttribDivisor(attr, 1)`. Re-upload it each frame with `bufferData(..., DYNAMIC_DRAW)`.
- **Vertex shader:** rotate the corner by `a_inst.w`, scale by `u_size`, translate by `a_inst.xy`, convert device pixels to clip space (`clip = p / u_res * 2 - 1`, flip Y), and set `v_uv.x = (corner.x + 0.5 + glyphIndex) / glyphCount`, `v_uv.y = corner.y + 0.5`.
- **Fragment shader:** `float a = texture(u_tex, v_uv).a; if (a < 0.01) discard; o = vec4(0.0, 0.0, 0.0, a);` (black glyphs; change the RGB for color).
- **Frame:** `clearColor(1,1,1,1)`, `clear`, enable blending `SRC_ALPHA, ONE_MINUS_SRC_ALPHA`, bind the VAO and atlas, `drawArraysInstanced(TRIANGLE_STRIP, 0, 4, N)`.
- **Resolution:** `dpr = min(devicePixelRatio, 2)`. Set `canvas.width/height` to `innerWidth/Height * dpr`, call `gl.viewport`, and set `u_res`. Run `layout()` on `resize`.

## 4. Layout

- Fit the grid inside the viewport with a 4% margin, preserving the cell aspect:
  - `cellW = min(availW / COLS, availH / (NROWS * CELL_ASPECT))`, `cellH = cellW * CELL_ASPECT`.
  - Center with `ox = (W - cellW*COLS)/2`, `oy = (H - cellH*NROWS)/2`.
- Home position of a particle: `hx = ox + (col + 0.5) * cellW`, `hy = oy + (row + 0.5) * cellH`.
- `glyphSize = cellW * 1.25` so neighboring glyphs nearly touch.

## 5. Motion (what makes it feel alive)

Each particle is `{ x, y, vx, vy, rot, vrot, hx, hy, glyph, phase, freq, amp, k, mass }`. Randomize `phase` (0..2π), `freq` (0.6..1.4), `amp` (3..10), `k` (7..12), and `mass` (0.7..1.3) per particle so every character moves differently.

Each physics step, with `dt` clamped (`min(elapsed, 1/30)` s):

1. **Spring home:** `a = (home - pos) * k`.
2. **Drift:** `ax += sin(t*freq + phase + hy*0.02) * amp`, `ay += cos(t*freq*0.8 + phase*1.3 + hx*0.015) * amp`. This is a per-particle flow field.
3. **Pointer repulsion** (only while `pointer.active`): within radius `R = cellW * 9`, add a force along the direction away from the pointer, scaled by `(1 - d/R)^2 * REPEL_S / (d + cellW)` with `REPEL_S ≈ 2.2e5`.
4. **Integrate:** `v = (v + a/mass*dt) * exp(-dt*2.2)`, then `pos += v*dt`.
5. **Rotation:** spring back upright and tilt with horizontal velocity: `vrot = (vrot + (-rot*6 + vx*0.0006)*dt) * exp(-dt*3)`, `rot += vrot*dt`.

Interactions:
- **Load:** `startScatter()` places particles randomly around home, so the image visibly assembles.
- **Click:** `scatter(260)` adds a random outward velocity to every particle.
- **Pointer coordinates:** convert `clientX/Y` to device pixels: `(e.clientX - r.left) * (canvas.width / r.width)`.

Keep motion subtle by default: small `amp`, moderate `k`, and high damping. Adjust only after viewing the result.

## 6. Rules and pitfalls

- **Single file.** Deliver `index.html` with no build step and no npm packages. Keep the page deployable on GitHub Pages (this repo deploys from `main` via `.github/workflows/static.yml`).
- **Skip spaces** when creating particles. Blank cells cost nothing and keep the picture clean.
- **Keep N bounded.** 250 columns is about 10k particles. Per-particle JS physics is fine at that size; past ~30k, move the physics to a shader or use fewer particles.
- **Clamp `dt`.** Tabs in the background otherwise cause huge jumps.
- **Don't allocate per frame.** Reuse the `Float32Array` instance buffer.
- **Show a fallback** if WebGL2 is missing, and check shader and link errors (`getShaderInfoLog`, `getProgramInfoLog`) so failures are visible.
- **Accessibility:** keep the `title` meaningful, make the fallback readable, and keep contrast high (black glyphs on white by default).
- **Set `UNPACK_FLIP_Y_WEBGL` to false** for the atlas, and keep the Y flip in the vertex shader in one place.
- **Don't ship debugging overlays** or extra dependencies.

## 7. Verify before finishing

1. Open the file in headless Chromium, using the pre-installed Playwright (`require('playwright').chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] })`). Do not run `playwright install`.
2. Collect `console` and `pageerror` events. There must be none.
3. Wait about 3 seconds, then take a screenshot at `deviceScaleFactor: 2` and look at it: the image should be recognizable and centered, not stretched, and mostly settled.
4. Move the pointer across the canvas and take a second screenshot to confirm repulsion works.
5. Resize the viewport (e.g. 390x844 and 1920x1080) and confirm the layout refits.
6. Report what you checked, plainly. If you could not run the browser, say so.

## Reference

`index.html` in this repo is a complete working example of every section above: 250-column JOJO grid, instanced WebGL2 glyph rendering, per-particle drift, pointer repulsion, click scatter, and a fallback message. Read it before starting a new page, and copy the structure rather than the data.
