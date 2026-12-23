# Art and asset specification

All graphics are drawn for this project, as Python code and ASCII pixel maps, and compiled by `tools/build_assets.py`.

## The hero: 小克, the Claude crab

The standing frame is fixed and may not be changed. Poses, expressions and costumes follow the Clawd animations of *Clawd on Desk* (with the artist's permission, see `NOTICE.md`). It is this 12 x 8 grid drawn at double size, 24 x 16 pixels, flat colour `CRAB` (#d97857), eyes `INK`:

```
..########..      two-unit arms on both sides of rows 2 and 3
..#E####E#..      eyes: one unit each, second row, second column from either side
############
############
..########..
..########..
..#.#..#.#..      four legs, one unit wide, two units long
..#.#..#.#..
```

* The silhouette is what makes it him: a wide block, two square eyes, straight arms, four short legs. No outline, no mouth, no eyebrows, no round shell, no gradient.
  Allowed details: a one-pixel `CRAB_M` shade under the body or on far legs, a `BLUSH` pixel pair next to the eyes when he is happy.
* He is a **paper doll**: body, clothes, eyes, arms, hat and tools are entities of their own, so every body can wear every expression and every costume. `tools/fitting.py` puts them together the way the script does
  (`build/art/looks.png`, `doing.png`, `eyes.png`, `bodies.png`) and is the reference for the placement rules:
  * The *rig* of a body frame gives `face` = (dx, n): eyes dx px right of the middle, lowest row n px above the feet line; and `head` = height of the top of his head.
  * Wearables carry `at` = (dx, n): middle dx px right of the middle of the head, lowest row n px below its top (negative: above). Things for the hand: the grip is dx px right of the middle of the picture and n px above its lowest row.
  * The arms are RECT entities 4 x 4 px (`ARMS` in `clawd.py`: distance from the body, row below the top of the head, size, in front or not): no graphics memory, and they glide from pose to pose.
  * All parts get the same tilt and sway, so the hardware bends the whole figure as one. Emotion comes from eyes, arms, timing and props.

## Style

160 x 96 pixels, 1990-2000s handheld and PC adventure look. Warm oranges, cream, muted greens, old wood browns. Light comes from the upper left.
Large calm surfaces, small lively details. Texture by sparse single pixels and short dashes, not by noise. Objects are separated by value: background mid-dark and low contrast, characters bright.
Dark edges use the darkest tone of the object's own ramp; pure `INK` only for eyes, gaps and deep shadow. Avoid checkerboard dithering on large areas (it costs UART bandwidth and flickers when scrolling).

**Terminal cost.** One terminal cell is 1 pixel wide and 2 pixels high. Two pixels of one cell with the same colour are the cheapest, long horizontal runs of one colour are nearly free. Prefer even y coordinates for horizontal edges.
Things that move all the time (water, screens, LEDs, fire glow) should be drawn with the cycling colours `WAT0..WAT3` and `GLOW_*`, which animate through the palette without re-sending pixels.

## Palette

64 base colours in `assets/palette.py`, fixed by index: 0 INK, 1-10 night and wood to paper, 11-15 crab ramp, 16-19 reds, 20-23 yellows, 24-29 greens, 30-34 sea, 35-38 blues, 39-41 purples, 42-47 greys to white,
48-52 sky (set at run time), 53 far hills, 54 near hills, 55 stars, 56-59 cycling water, 60-63 glowing colours. Colours 47..55 and 60..63 ignore ambient light: they glow in the dark.
The hardware shows every colour at 4 light levels, so scenes are drawn as in full daylight; night and lamps happen in the engine.

## Drawing API (`tools/pixart.py`)

`Canvas(w, h, fill=None)`; colours are palette numbers or `None` (transparent). `px[y][x]`, `set`, `get`, `rect(x,y,w,h,c)`, `frame`, `hline`, `vline`, `line`, `disc`, `ring`, `ellipse`, `poly`, `dither(x,y,w,h,a,b,amount)`,
`vgrad(x,y,w,h,[colours])`, `speckle(x,y,w,h,c,density,seed)`, `paste(other,x,y,flip=False)`, `flipped()`, `shifted(dx,dy)`, `recolor({a:b})`, `outline(c)`, `Canvas.ascii(rows, key)` with `key = {'#': CRAB, '.': None}`, `save_png(path, scale)`.

**Sprites.** A module `assets/sprites/<name>.py` defines `ANIMS`, a list of `Anim(name, frames, tpf, mode)`; `frames` are canvases of equal size, width a multiple of 8 (at most 56), height 1..64. `tpf` = ticks per frame (1..32), `mode` = `LOOP`, `ONCE`, `PINGPONG`, `HOLD`.
The anchor is the bottom centre. All frames of one animation together use at most 15 colours, at most 16 frames; the builder packs all animations into the 16 sprite sub-palettes 16..31. `HOLD` animations are frame sets that scripts select by number. More options:
* `split`: lowest row of the upper body for the hardware pose. `at`: see above.
* `fixed=[c1, c2, ...]`: animations with the same list share a private sub-palette in which these colours are the pixel values 1, 2, ... so that a script can recolour them (magic turns 小克 into a frog; the shiny suit cycles through a rainbow).
* `strip=True`: a collection of any number of small pictures (items, eyes, signs) with a sub-palette per picture. `CONSTS` gives numbers to names (`IT_FISH`, `EYE_HAPPY`), `TABLES` are copied into `assets.pin`.

**Scenes.** A module `assets/scenes/<name>.py` defines `SCENE = Scene(name, map_id, tiles_w, tiles_h)` with
`back` (canvas of w*8 x h*8, transparent where the backdrop shows), `front` (drawn over characters, may be empty), `solid`, `platform` (sets of tile coordinates, or rectangles through `scene.solid_rect(tx,ty,tw,th)`),
`spots` (`{"BED": (x_px, y_px)}`: places scripts walk to; y is the floor line), `wrap` and `bg` = `{"mode": 0..4, "a": v, "b": v, "c": v}` with the register values of HARDWARE.md section 12 (missing keys are 0; a and b may name a 16 x 16 px tile set for wallpaper). A tile cell holds either a back tile or a front tile; if both are drawn in the same cell the builder merges the back pixels below the front ones and reports it. In a solid or platform cell the collision attribute wins and front pixels are merged onto the back tile.

**Tile sets.** `TILES = [TileSet(name, canvas)]` in a scene or in `assets/scenes/common.py`: loose 8 x 8 tiles for scripts (crops, ores, furniture stamps); exported as `T_<NAME>` = world cell value (tile and sub-palette, attribute bits 0) of the first tile, numbered row by row, with `T_<NAME>_W`, `T_<NAME>_H` in tiles.
A set uses one sub-palette (the same number in every map) and consecutive tile numbers, its tiles are never merged. A scene that paints exactly the picture of a set tile uses that tile. The entity engine recognises `WATER` and `LADDER` by their tile numbers, so scenes paint them on tile boundaries.

**How 16 maps fit into 1023 tiles.** Every map has 16 sub-palettes of its own (loaded by the script on entry; the first ones belong to the tile sets). Tiles of the same shape in other colours share their graphics across maps. A tile that occurs once or twice in a map and differs from another one in at most three pixels becomes that one, unless its cell is listed in `scene.keep`.
So: align things to the 8 px grid, repeat middles, and look at the numbers the builder prints. `scene.hills` = 256 pairs (near, far) replaces the skyline of the backdrop, `scene.look` changes run-time colours for the preview.

## Builder output

`python3 tools/build_assets.py` writes `mem/gfx_b0..3.mem` (14 336 rows of 36 bits: one hex digit that belongs to the compiler, see PINCH.md, and 8 digits of pixels), `mem/world_b0..2.mem` (16 bits, 12 288 cells), always complete files padded with zeros, `mem/pal_rg.mem` and `mem/pal_b.mem` (64 base colours: {red, green} and blue), `mem/vidtab.mem` (1024 x 16 bits: 0..511 sub-palettes, 512..767 hill heights {near, far}, rest 0),
`mem/life_forms.mem`, `game/gen/assets.pin` and preview sheets in `build/art/`. It fails when a limit is exceeded and prints the usage: tiles (limit 1023), graphics rows (limit 14336), sub-palettes (16 + 16), world words (limit 12288).

`game/gen/assets.pin` contains
* `A_<ANIM>` numbers and `table ANIM`, 4 words per animation: gfx; shape; `{000, pal[4:0], 1, mode[1:0], tpf-1[4:0]}` (restart bit set); `{split[4:0], aux[10:0]}` with aux = `{dx[5:0], n[4:0]}` of `at`, or for bodies the index of their first frame in `RIG`;
* `table RIG`, one word per body frame: `{head[6:0], face dx[3:0], face height[4:0]}`; `table ARMS`, two words per arm pose; constants `ARM_*`, `EYE_*`, `IT_*`, `EM_*`;
* strips: `G_<NAME>` first graphics row, `R_<NAME>` rows per picture, `table PAL_<NAME>` sub-palette of every picture;
* `C_<NAME>` colour numbers of `assets/palette.py` and `LIT` = 0xC0 (full light, for text styles);
* `T_<SET>` cell values with `_W`, `_H`;
* `M_<MAP>` ids, `M_<MAP>_BASE`, `_W`, `_H`, and `table MAPS`, 8 words per map id 0..15: tile RAM address, dimensions, backdrop mode, BGA, BGB, BGC, tile RAM address of its 16 sub-palettes (128 words, two colours each), tile RAM address of its skyline (256 words);
* `S_<MAP>_<SPOT>_X`, `_Y` in pixels.

`mem/life_forms.mem`: 16 creature forms x 2 phases, each 8 x 4 pixels with 2 bits per pixel; one line = one form phase, 64 bits, row 0 first, leftmost pixel in the top bits. Source: `assets/sprites/creatures.py`, which defines `FORMS`, 16 pairs (phase 0, phase 1) of 8 x 4 canvases with the values 1, 2, 3 or None.
