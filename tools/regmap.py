#!/usr/bin/env python3
"""CLAWD.OS memory map - the single source of truth.

Generates
    rtl/gen/regs_pkg.sv        addresses and bit positions for the RTL
    game/gen/regs.pin          the same names for the Pinch game scripts
    docs/spec/REGISTERS.md     the human-readable table

Run:  python3 tools/regmap.py            (writes the three files)
      python3 tools/regmap.py --check    (fails if a generated file is stale)

All addresses are 16-bit WORD addresses, every word is 16 bits wide.
Addresses below 0x2000 can be reached with the direct LDG/STG instructions.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# Blocks: name, base, size in words, owner module, description
# ---------------------------------------------------------------------------
BLOCKS = [
    ("DRAM",    0x0000, 0x1000, "claw_core",       "Data RAM (globals; first 512 words are the save image)"),
    ("ENT",     0x1000, 0x0400, "entity_ram",      "Entity table, 64 entities x 16 words"),
    ("SYS",     0x1400, 0x0040, "sys_regs",        "Time, terminal status, performance counters, physics constants"),
    ("INP",     0x1440, 0x0020, "input_ctrl",      "Virtual pad, events, switches, mouse"),
    ("LED",     0x1460, 0x0020, "led_engine",      "RGB / mono LED animation engine"),
    ("VID",     0x1480, 0x0040, "compositor",      "Camera, backdrop, layers"),
    ("LIGHT",   0x14C0, 0x0040, "compositor",      "8 light sources"),
    ("PAL",     0x1500, 0x0040, "palette_engine",  "Ambient light, fades, themes, colour cycling"),
    ("MAPTAB",  0x1540, 0x0020, "world_mem",       "16 map descriptors"),
    ("FLASH",   0x1560, 0x0020, "flash_ctrl",      "Guarded SPI flash save engine"),
    ("PALBASE", 0x1580, 0x0080, "palette_engine",  "64 base colours (24-bit)"),
    ("SUBPAL",  0x1600, 0x0200, "compositor",      "32 sub-palettes x 16 entries"),
    ("EMIT",    0x1800, 0x0080, "particle_engine", "16 particle emitters"),
    ("PTYPE",   0x1880, 0x0040, "particle_engine", "16 particle types"),
    ("PART",    0x18C0, 0x0020, "particle_engine", "Particle engine control"),
    ("CA",      0x18E0, 0x0020, "ca_engine",       "Cellular automaton control"),
    ("LIFE",    0x1900, 0x0080, "life_engine",     "Artificial-life engine"),
    ("PATH",    0x1980, 0x0020, "path_engine",     "2 flow-field path finders"),
    ("WIN",     0x19A0, 0x0030, "term_engine",     "6 text windows"),
    ("TSTYLE",  0x19D0, 0x0010, "term_engine",     "16 text styles {bg,fg}"),
    ("HILLS",   0x1A00, 0x0100, "compositor",      "Parallax hill heights {near,far}"),
    ("HIT",     0x1B00, 0x0100, "entity_engine",   "Entity overlap matrix, 64 x 4 words"),
    ("VEG",     0x1C00, 0x0400, "life_engine",     "Vegetation / moisture grid, 8 maps x 128 columns"),
    ("TEXT",    0x2000, 0x0800, "term_engine",     "Text cells {style[15:12], code[11:0]}"),
    ("FBUF",    0x2800, 0x0080, "flash_ctrl",      "Flash page buffer, 128 words"),
    ("PFIELD",  0x3000, 0x1000, "path_engine",     "Flow fields, 2 x 32 x 32"),
    ("WORLD",   0x4000, 0x4000, "world_mem",       "Tile map RAM (12K words fitted by default)"),
]

# ---------------------------------------------------------------------------
# Scalar registers: block, offset, name, access, reset, description
# access: R, W, RW, RC (read has a side effect)
# ---------------------------------------------------------------------------
REGS = [
    # --- SYS ---------------------------------------------------------------
    ("SYS", 0,  "TICK",      "R",  0, "Simulation tick counter, low 16 bits (30 per second)"),
    ("SYS", 1,  "TICKHI",    "R",  0, "Simulation tick counter, high 16 bits"),
    ("SYS", 2,  "FRAME",     "R",  0, "Frames sent to the terminal, low 16 bits"),
    ("SYS", 3,  "CTRL",      "RW", 1, "b0 RENDER_EN, b1 FREEZE (physics, particles, life and CA stop; threads run), b2 DIRECT (0 = OSC 4 indexed colour, 1 = 24-bit SGR colour)"),
    ("SYS", 4,  "CMD",       "W",  0, "write-1 pulses: b0 force full redraw, b1 re-send terminal init, b2 clear CONN flag, b3 detach (restore terminal and stop drawing)"),
    ("SYS", 5,  "TERM",      "R",  0, "b0 terminal present, b1 key-release events available, b2 CONN: a terminal connected since the flag was cleared"),
    ("SYS", 6,  "TCOLS",     "R",  160, "Terminal width in cells"),
    ("SYS", 7,  "TROWS",     "R",  50, "Terminal height in cells"),
    ("SYS", 8,  "BAUD",      "R",  0, "UART rate in units of 100 baud (20000 = 2 Mbaud)"),
    ("SYS", 9,  "FPS",       "R",  0, "Frames sent during the last second"),
    ("SYS", 10, "TXRATE",    "R",  0, "Bytes sent during the last second / 16"),
    ("SYS", 11, "DIRTY",     "R",  0, "Cells re-sent in the last frame"),
    ("SYS", 12, "CYC_ENT",   "R",  0, "Clocks / 16 used by the entity engine in the last tick"),
    ("SYS", 13, "CYC_CPU",   "R",  0, "Clocks / 16 until all threads slept in the last tick"),
    ("SYS", 14, "CYC_PART",  "R",  0, "Clocks / 16 used by the particle engine in the last tick"),
    ("SYS", 15, "CYC_LIFE",  "R",  0, "Clocks / 16 used by the life engine in the last tick"),
    ("SYS", 16, "CYC_CA",    "R",  0, "Clocks / 16 used by the CA engine in the last tick"),
    ("SYS", 17, "CYC_COMP",  "R",  0, "Clocks / 16 used by the compositor in the last frame"),
    ("SYS", 18, "CYC_SCAN",  "R",  0, "Clocks / 1024 used by the terminal scan in the last frame"),
    ("SYS", 19, "THREADS",   "R",  0, "Number of live (not halted) hardware threads"),
    ("SYS", 20, "OVERRUN",   "R",  0, "Ticks that started late (saturating)"),
    ("SYS", 21, "VERSION",   "R",  0x0100, "Hardware version, major.minor in BCD bytes"),
    ("SYS", 22, "CLKMHZ",    "R",  0, "System clock in MHz"),
    ("SYS", 23, "RNG",       "R",  0, "A new random word every read"),
    ("SYS", 24, "CFG_ENT",   "R",  0, "Number of entities built in"),
    ("SYS", 25, "CFG_PART",  "R",  0, "Number of particles built in"),
    ("SYS", 26, "CFG_LIFE",  "R",  0, "Number of creatures built in"),
    ("SYS", 27, "THR_LO",    "R",  0, "Live mask, threads 15..0"),
    ("SYS", 28, "THR_HI",    "R",  0, "Live mask, threads 31..16"),
    ("SYS", 29, "UPTIME",    "R",  0, "Seconds since reset, low 16 bits"),
    ("SYS", 48, "GRAV",      "RW", 9, "Entity gravity, 1/32 px per tick^2"),
    ("SYS", 49, "VMAX",      "RW", 160, "Terminal fall speed, 1/32 px per tick (must stay below 224)"),
    ("SYS", 50, "FRIC",      "RW", 3, "Ground friction for FRICT entities, 1/32 px per tick^2"),
    ("SYS", 51, "WATER_LO",  "RW", 0x3FF, "First tile index that counts as water"),
    ("SYS", 52, "WATER_HI",  "RW", 0, "Last tile index that counts as water"),
    ("SYS", 53, "LADDER_LO", "RW", 0x3FF, "First tile index that counts as a ladder"),
    ("SYS", 54, "LADDER_HI", "RW", 0, "Last tile index that counts as a ladder"),
    # --- INP ---------------------------------------------------------------
    ("INP", 0,  "PAD",       "R",  0, "Held virtual pad bits (keyboard and board buttons merged)"),
    ("INP", 1,  "PADP",      "R",  0, "Pad bits pressed since the previous tick"),
    ("INP", 2,  "PADR",      "R",  0, "Pad bits released since the previous tick"),
    ("INP", 3,  "EVT",       "RC", 0, "Pop one event: {type[15:12], code[11:0]}, 0 = empty"),
    ("INP", 4,  "SW",        "R",  0, "b3..0 slide switches, b7..4 changed since the previous tick"),
    ("INP", 5,  "BTN",       "R",  0, "b3..0 debounced buttons, b7..4 long-press active"),
    ("INP", 6,  "BTNMAP",    "RW", 0x0154, "4 x 4 bits: pad bit driven by BTN3..BTN0, which is their order on the board from left to right (15 = none)"),
    ("INP", 7,  "MX",        "R",  0, "Mouse x in view pixels"),
    ("INP", 8,  "MY",        "R",  0, "Mouse y in view pixels"),
    ("INP", 9,  "MB",        "R",  0, "b0 left, b1 middle, b2 right held; b8 moved, b9 wheel up, b10 wheel down since the previous tick"),
    ("INP", 10, "KEYHOLD",   "RW", 5, "Ticks a key stays held when the terminal sends no release events"),
    # --- LED ---------------------------------------------------------------
    ("LED", 20, "MASTER",    "RW", 64, "Global LED brightness limit, 0..255"),
    # --- VID ---------------------------------------------------------------
    ("VID", 0,  "CAMX",      "RW", 0, "Camera x in world pixels (signed)"),
    ("VID", 1,  "CAMY",      "RW", 0, "Camera y in world pixels (signed, bit 0 ignored)"),
    ("VID", 2,  "MAP",       "RW", 0, "Map shown, 0..15"),
    ("VID", 3,  "BGMODE",    "RW", 0, "Backdrop: 0 flat, 1 sky, 2 wallpaper, 3 cave, 4 circuit"),
    ("VID", 4,  "BGA",       "RW", 0, "Backdrop parameter A (HARDWARE.md section 12)"),
    ("VID", 5,  "BGB",       "RW", 0, "Backdrop parameter B"),
    ("VID", 6,  "BGC",       "RW", 0, "Backdrop parameter C"),
    ("VID", 7,  "STARS",     "RW", 0, "Star density, 0..255"),
    ("VID", 9,  "LAYERS",    "RW", 0x1FF, "Layer enables: b0 backdrop, b1 tiles, b2 CA, b3 entities, b4 front tiles, b5 life, b6 particles, b7 lighting, b8 HUD entities"),
    ("VID", 10, "AMBIENT",   "RW", 0, "Light added everywhere, 0..63 (48 = fully lit)"),
    # --- PAL ---------------------------------------------------------------
    ("PAL", 16, "FADE",      "RW", 128, "Global brightness, 0 black .. 128 normal"),
    ("PAL", 17, "FLASH",     "RW", 0, "White added to every colour, 0..255"),
    ("PAL", 18, "THEME",     "RW", 0, "0 normal, 1 green LCD, 2 amber monitor, 3 blue-grey print"),
    ("PAL", 19, "SAT",       "RW", 128, "Colour saturation, 0 grey .. 128 normal"),
    ("PAL", 20, "UNLIT0",    "RW", 0, "Colours 15..0 that ignore ambient light"),
    ("PAL", 21, "UNLIT1",    "RW", 0, "Colours 31..16 that ignore ambient light"),
    ("PAL", 22, "UNLIT2",    "RW", 0x8000, "Colours 47..32 that ignore ambient light"),
    ("PAL", 23, "UNLIT3",    "RW", 0xF0FF, "Colours 63..48 that ignore ambient light"),
    # --- FLASH -------------------------------------------------------------
    ("FLASH", 0, "FCMD",     "W",  0, "1 read page, 2 erase the 64 KB sector of FPAGE, 3 program page, 4 read JEDEC id"),
    ("FLASH", 1, "FARM",     "W",  0, "Write 0xC1A0 then 0x5AFE to arm ONE erase or program command"),
    ("FLASH", 2, "FPAGE",    "RW", 0, "256-byte page number inside the save region (0..2047)"),
    ("FLASH", 3, "FSTAT",    "R",  0, "b0 busy, b1 last command refused, b2 armed"),
    ("FLASH", 4, "FID_HI",   "R",  0, "JEDEC manufacturer and type"),
    ("FLASH", 5, "FID_LO",   "R",  0, "JEDEC capacity in the high byte"),
    # --- PART --------------------------------------------------------------
    ("PART", 0, "WIND",      "RW", 0, "Wind speed, signed, 1/16 px per tick"),
    ("PART", 1, "PLIVE",     "R",  0, "Live particles after the last update"),
    ("PART", 2, "PCMD",      "W",  0, "b0 remove all particles"),
    ("PART", 3, "PDROP",     "R",  0, "Particles not spawned in the last tick because the pool was full"),
    # --- CA ----------------------------------------------------------------
    ("CA", 0,  "CACTL",      "RW", 0, "b3..0 generations per tick, b4 rule (0 materials, 1 Critters), b5 draw"),
    ("CA", 1,  "CAOX",       "RW", 0, "World x of grid column 0"),
    ("CA", 2,  "CAOY",       "RW", 0, "World y of grid row 0"),
    ("CA", 3,  "CAX",        "RW", 0, "Command x, 0..159"),
    ("CA", 4,  "CAY",        "RW", 0, "Command y, 0..95"),
    ("CA", 5,  "CAW",        "RW", 1, "Command width, or brush radius"),
    ("CA", 6,  "CAH",        "RW", 1, "Command height"),
    ("CA", 7,  "CAMAT",      "RW", 0, "b3..0 material, b4 only onto empty cells, b15..8 fill probability (255 = always)"),
    ("CA", 8,  "CACMD",      "W",  0, "1 fill rectangle, 2 read cell (x,y), 3 clear grid, 4 round brush"),
    ("CA", 9,  "CAVAL",      "R",  0, "Result of command 2"),
    ("CA", 10, "CASTAT",     "R",  0, "b0 commands waiting or running, b1 command queue full"),
    ("CA", 11, "CACSEL",     "RW", 0, "Material counted by CACOUNT"),
    ("CA", 12, "CACOUNT",    "R",  0, "Cells of material CACSEL after the last tick"),
    # --- LIFE --------------------------------------------------------------
    ("LIFE", 80, "LCTL",     "RW", 0, "b0 night, b1 rain, b2 ecology on (energy, birth, death)"),
    ("LIFE", 81, "LSX",      "RW", 0, "Spawn x, px"),
    ("LIFE", 82, "LSY",      "RW", 0, "Spawn y, px"),
    ("LIFE", 83, "LSG",      "RW", 0, "Spawn genome, 12 bits (0xFFFF = random)"),
    ("LIFE", 84, "LSPAWN",   "W",  0, "{count[15:8], map[7:4], 0, species[2:0]}: spawn count creatures around (LSX, LSY)"),
    ("LIFE", 85, "LQX",      "RW", 0, "Query x, px"),
    ("LIFE", 86, "LQY",      "RW", 0, "Query y, px"),
    ("LIFE", 87, "LQSEL",    "RW", 0, "{species mask[15:8], map[7:4]}"),
    ("LIFE", 88, "LNIDX",    "R",  0, "Index of the nearest matching creature (0xFFFF = none)"),
    ("LIFE", 89, "LNDIST",   "R",  0, "Its distance |dx|+|dy| in px"),
    ("LIFE", 90, "LNGENE",   "R",  0, "Its genome"),
    ("LIFE", 91, "LKILL",    "W",  0, "Remove the creature with this index"),
    ("LIFE", 92, "LCLEAR",   "W",  0, "Remove all creatures of the species in b2..0 (b3 = all species)"),
    ("LIFE", 93, "LBIRTHS",  "R",  0, "Births since reset (wraps)"),
    ("LIFE", 94, "LDEATHS",  "R",  0, "Deaths since reset (wraps)"),
    ("LIFE", 95, "LTOTAL",   "R",  0, "Living creatures"),
]

# ---------------------------------------------------------------------------
# Register arrays (records): name, base, count, stride, fields[(name, access, desc)]
# ---------------------------------------------------------------------------
RECORDS = [
    ("ENT", 0x1000, 64, 16, "Entity", [
        ("x",       "RW", "Centre x, signed 10.5 px"),
        ("y",       "RW", "Feet line y (first pixel row below the body), signed 10.5 px"),
        ("vx",      "RW", "Velocity x, 1/32 px per tick"),
        ("vy",      "RW", "Velocity y, 1/32 px per tick"),
        ("flags",   "RW", "EF_* bits"),
        ("attr",    "RW", "b3..0 map, b8..4 sub-palette, b10..9 layer, b11 shadow on the floor"),
        ("gfx",     "RW", "Graphics row address of frame 0; RECT: b5..0 colour"),
        ("shape",   "RW", "b7..0 height px, b10..8 width in 8-px words, b14..11 frames-1; RECT: b15..8 width px"),
        ("actl",    "RW", "b4..0 ticks per frame - 1, b6..5 mode, b7 restart, b11..8 held frame"),
        ("ast",     "R",  "Engine state: b3..0 frame, b8..4 timer, b9 direction, b15 finished"),
        ("box",     "RW", "Collision box: b5..0 half width px, b13..8 height px"),
        ("contact", "R",  "EC_* bits, b15..6 tile index under the feet"),
        ("u0",      "RW", "Free for scripts"),
        ("u1",      "RW", "Free for scripts"),
        ("u2",      "RW", "Free for scripts"),
        ("pose",    "RW", "Squash and stretch: b3..0 tilt, b7..4 sway, b10..8 stretch (all signed), b15..11 split row"),
    ]),
    ("RGB", 0x1460, 4, 4, "RGB LED channel", [
        ("mode",   "RW", "b3..0 pattern (RP_*), b15..8 speed"),
        ("ca",     "RW", "Colour A, RGB565"),
        ("cb",     "RW", "Colour B, RGB565"),
        ("bright", "RW", "b7..0 brightness, b15..8 phase offset"),
    ]),
    ("MLED", 0x1470, 4, 1, "Mono LED", [
        ("mode",   "RW", "b2..0 pattern (MP_*), b7..3 brightness, b15..8 speed"),
    ]),
    ("LIGHT", 0x14C0, 8, 4, "Light source", [
        ("x",      "RW", "World x, px"),
        ("y",      "RW", "World y, px"),
        ("ctl",    "RW", "b7..0 radius px, b11..8 falloff shift, b14..12 flicker, b15 enable"),
        ("rsv",    "RW", "Reserved"),
    ]),
    ("LVL", 0x1500, 4, 4, "Light level colour transform", [
        ("mul_rg", "RW", "{red[15:8], green[7:0]} multiplier, 128 = 1.0"),
        ("mul_b",  "RW", "Blue multiplier"),
        ("add_rg", "RW", "{red[15:8], green[7:0]} offset"),
        ("add_b",  "RW", "Blue offset"),
    ]),
    ("CYC", 0x1518, 4, 2, "Colour cycle", [
        ("sel",    "RW", "b5..0 first colour, b10..8 length-1, b14 reverse, b15 enable"),
        ("period", "RW", "Ticks per step"),
    ]),
    ("MAPTAB", 0x1540, 16, 2, "Map descriptor", [
        ("base",   "RW", "Word offset of the map inside WORLD"),
        ("dim",    "RW", "b7..0 width in tiles, b14..8 height in tiles, b15 wrap horizontally (width must be a power of two)"),
    ]),
    ("PALBASE", 0x1580, 64, 2, "Base colour", [
        ("rg",     "RW", "{red[15:8], green[7:0]}"),
        ("b",      "RW", "Blue"),
    ]),
    ("EMIT", 0x1800, 16, 8, "Particle emitter", [
        ("x",      "RW", "Left edge of the spawn box, px"),
        ("y",      "RW", "Top edge of the spawn box, px"),
        ("size",   "RW", "{height[15:8], width[7:0]} of the spawn box, px"),
        ("vel",    "RW", "{vy[15:8], vx[7:0]}, signed, 1/16 px per tick"),
        ("spread", "RW", "b3..0 log2 random vx, b7..4 log2 random vy, b11..8 log2 random life"),
        ("rate",   "RW", "Particles per tick, unsigned 8.8"),
        ("life",   "RW", "b7..0 lifetime in ticks, b11..8 particle type"),
        ("ctl",    "RW", "b0 enable, b1 x and y are screen pixels, b15..8 burst count (spawned once, then cleared)"),
    ]),
    ("PTYPE", 0x1880, 16, 4, "Particle type", [
        ("dyn",    "RW", "b7..0 gravity (signed, 1/256 px per tick^2), b10..8 wind shift, b11 wind on, b15..12 log2 turbulence"),
        ("hit",    "RW", "b1..0 on tile hit (0 ignore, 1 die, 2 bounce, 3 stick), b5..2 become type (0 = just die), b8..6 shape, b11..9 drag shift (0 = off), b12 twinkle"),
        ("col0",   "RW", "b5..0 oldest colour, b11..6 next colour, b15..12 age shift"),
        ("col1",   "RW", "b5..0 third colour, b11..6 newest colour"),
    ]),
    ("SPEC", 0x1900, 8, 8, "Creature species", [
        ("flags",  "RW", "b7..0 LS_* bits, b15..8 maximum speed in 1/16 px per tick"),
        ("steer",  "RW", "b3..0 log2 wander, b7..4 cohesion shift, b11..8 alignment shift, b15..12 attractor gain"),
        ("x0",     "RW", "Habitat left, px"),
        ("x1",     "RW", "Habitat right, px"),
        ("y0",     "RW", "Habitat top, px"),
        ("y1",     "RW", "Habitat bottom, px"),
        ("home",   "RW", "b3..0 map, b15..8 population limit"),
        ("look",   "RW", "b5..0 second colour, b11..6 third colour, b15..12 pixel form"),
    ]),
    ("ATTR", 0x1940, 4, 4, "Attractor", [
        ("x",      "RW", "World x, px"),
        ("y",      "RW", "World y, px"),
        ("sel",    "RW", "b7..0 radius px, b15..8 species mask"),
        ("ctl",    "RW", "b3..0 map, b14 repel, b15 enable"),
    ]),
    ("PATH", 0x1980, 2, 4, "Flow field", [
        ("target", "RW", "{tile y[15:8], tile x[7:0]}"),
        ("origin", "RW", "{tile y[15:8], tile x[7:0]} of the 32 x 32 window"),
        ("ctl",    "RW", "b3..0 map, b5..4 mode (0 fly, 1 walk, 2 dig), b15 write 1 to start"),
        ("stat",   "R",  "b0 busy or queued, b1 field valid"),
    ]),
    ("WIN", 0x19A0, 6, 8, "Text window", [
        ("ctl",    "RW", "b0 visible"),
        ("x",      "RW", "Left column, signed"),
        ("y",      "RW", "Top row, signed"),
        ("w",      "RW", "Columns"),
        ("h",      "RW", "Rows"),
        ("base",   "RW", "First cell inside TEXT"),
        ("r6",     "RW", "Reserved"),
        ("r7",     "RW", "Reserved"),
    ]),
]

# Raw memories visible to scripts: name, base, words, access, description
MEMS = [
    ("SUBPAL",  0x1600, 512,   "RW", "Sub-palettes: [pal*16 + pixel value] = base colour"),
    ("MATCOL",  0x18F0, 16,    "RW", "CA material colours: b5..0 colour A, b11..6 colour B"),
    ("LPOP",    0x1960, 8,     "R",  "Living creatures per species"),
    ("HUETAB",  0x1968, 8,     "RW", "Creature hue gene to colour: b5..0"),
    ("TSTYLE",  0x19D0, 16,    "RW", "Text style: {background[15:8], foreground[7:0]} palette indices"),
    ("HILLS",   0x1A00, 256,   "RW", "Backdrop hills: {near height[15:8], far height[7:0]}"),
    ("HIT",     0x1B00, 256,   "R",  "Overlap mask of entity e: HIT[e*4 + k], entities k*16..k*16+15"),
    ("VEG",     0x1C00, 1024,  "RW", "[map*128 + tile column] = {moisture[15:8], vegetation[7:0]}, maps 0..7"),
    ("TEXT",    0x2000, 2048,  "RW", "Text cells: {style[15:12], glyph code[11:0]}, code 0 = transparent"),
    ("FBUF",    0x2800, 128,   "RW", "Flash page buffer"),
    ("PFIELD",  0x3000, 2048,  "R",  "[field*1024 + row*32 + col] = {distance[8:3], direction[2:0]}"),
    ("WORLD",   0x4000, 16384, "RW", "Tile cells: {attr[15:14], sub-palette[13:10], tile[9:0]}"),
]

# ---------------------------------------------------------------------------
# Constants shared by RTL and scripts: (prefix group, [(name, value, desc)])
# ---------------------------------------------------------------------------
CONSTS = [
    ("Pad bits", [
        ("PB_LEFT", 1 << 0, ""), ("PB_RIGHT", 1 << 1, ""), ("PB_UP", 1 << 2, ""), ("PB_DOWN", 1 << 3, ""),
        ("PB_A", 1 << 4, "confirm / jump: space, enter, z, j"), ("PB_B", 1 << 5, "cancel: x, k, escape, backspace"),
        ("PB_MENU", 1 << 6, "tab, m, i"), ("PB_X", 1 << 7, "extra action: c, l, e"),
    ]),
    ("Event types (INP_EVT bits 15..12)", [
        ("EV_KEY", 1, "printable key or control code; code = character"),
        ("EV_BTN", 2, "board button short press; code = button"),
        ("EV_LONG", 3, "board button held 0.8 s; code = button"),
        ("EV_DOUBLE", 4, "board button double press; code = button"),
        ("EV_COMBO", 5, "two or more buttons held together 0.8 s; code = mask"),
        ("EV_SWITCH", 6, "slide switch moved; code = {switch[7:4], value[0]}"),
        ("EV_CONN", 7, "terminal connected (code 1) or lost (code 0)"),
        ("EV_CLICK", 8, "mouse button pressed; code = button"),
    ]),
    ("Entity flags", [
        ("EF_ACTIVE", 1 << 0, "slot in use"), ("EF_PHYS", 1 << 1, "integrate velocity"),
        ("EF_GRAV", 1 << 2, "apply gravity"), ("EF_TILE", 1 << 3, "collide with tiles and map edges"),
        ("EF_BOUNCE", 1 << 4, "reverse at half speed on hits"), ("EF_STEP", 1 << 5, "climb one-tile steps while walking"),
        ("EF_AUTOFACE", 1 << 6, "FLIPX follows the sign of vx"), ("EF_FLIPX", 1 << 7, "mirror left-right"),
        ("EF_FLIPY", 1 << 8, "mirror top-bottom"), ("EF_SENSE", 1 << 9, "takes part in the HIT matrix"),
        ("EF_GHOST", 1 << 10, "draw every other pixel"), ("EF_WHITE", 1 << 11, "draw all pixels white"),
        ("EF_RECT", 1 << 12, "solid rectangle instead of a sprite"), ("EF_SCREEN", 1 << 13, "x and y are screen coordinates"),
        ("EF_X2", 1 << 14, "draw at double size"), ("EF_HIDE", 1 << 15, "simulate but do not draw"),
    ]),
    ("Entity contacts", [
        ("EC_GROUND", 1 << 0, "standing on something"), ("EC_LEFT", 1 << 1, "hit a wall on the left"),
        ("EC_RIGHT", 1 << 2, "hit a wall on the right"), ("EC_CEIL", 1 << 3, "hit a ceiling"),
        ("EC_WATER", 1 << 4, "body centre in water"), ("EC_LADDER", 1 << 5, "body centre on a ladder"),
    ]),
    ("Entity layers (attr bits 10..9)", [
        ("LAYER_SKY", 0, "behind the tiles"), ("LAYER_MAIN", 1, "between back and front tiles"),
        ("LAYER_FRONT", 2, "over the front tiles"), ("LAYER_HUD", 3, "after lighting, always fully lit"),
    ]),
    ("Animation modes (actl bits 6..5)", [
        ("AM_LOOP", 0, ""), ("AM_ONCE", 1, "stop on the last frame"), ("AM_PINGPONG", 2, ""), ("AM_HOLD", 3, "show the held frame"),
    ]),
    ("Tile attributes (WORLD bits 15..14)", [
        ("TA_BACK", 0, "drawn behind entities, no collision"), ("TA_SOLID", 1, "drawn behind entities, solid"),
        ("TA_PLATFORM", 2, "drawn behind entities, solid from above only"), ("TA_FRONT", 3, "drawn over entities, no collision"),
    ]),
    ("RGB LED patterns", [
        ("RP_OFF", 0, ""), ("RP_SOLID", 1, "colour A"), ("RP_BREATHE", 2, "fade A to B and back"),
        ("RP_BLINK", 3, "switch between A and B"), ("RP_FIRE", 4, "random flicker between A and B"),
        ("RP_RAINBOW", 5, "hue wheel"), ("RP_HEART", 6, "double pulse of A over B"),
        ("RP_STORM", 7, "B with rare white-hot flashes of A"), ("RP_CHASE", 8, "breathe with the phase offset"),
        ("RP_SPARK", 9, "short random pops of A"),
    ]),
    ("Mono LED patterns", [
        ("MP_OFF", 0, ""), ("MP_ON", 1, ""), ("MP_BREATHE", 2, ""), ("MP_BLINK", 3, ""),
        ("MP_HEART", 4, "double pulse"), ("MP_FLICKER", 5, ""),
    ]),
    ("CA materials", [
        ("CM_EMPTY", 0, ""), ("CM_WALL", 1, ""), ("CM_SAND", 2, ""), ("CM_WATER", 3, ""), ("CM_OIL", 4, ""),
        ("CM_LAVA", 5, ""), ("CM_FIRE", 6, ""), ("CM_SMOKE", 7, ""), ("CM_STEAM", 8, ""), ("CM_PLANT", 9, ""),
        ("CM_WOOD", 10, ""), ("CM_ICE", 11, ""), ("CM_ACID", 12, ""), ("CM_POWDER", 13, "gunpowder"),
        ("CM_SEED", 14, "falls, sprouts on sand"), ("CM_SPRING", 15, "endless water source"),
    ]),
    ("Creature species flags", [
        ("LS_ON", 1 << 0, "species simulated"), ("LS_SCHOOL", 1 << 1, "cohesion and alignment"),
        ("LS_GROUND", 1 << 2, "walks along the habitat floor"), ("LS_LIGHT", 1 << 3, "drawn to the four attractors"),
        ("LS_ECO", 1 << 4, "eats vegetation, breeds and starves"), ("LS_DAY", 1 << 5, "active by day"),
        ("LS_NIGHT", 1 << 6, "active at night"), ("LS_GLOW", 1 << 7, "blinks like a firefly"),
    ]),
    ("Path directions (PFIELD bits 2..0)", [
        ("PD_NONE", 0, "unreachable"), ("PD_LEFT", 1, ""), ("PD_RIGHT", 2, ""), ("PD_UP", 3, ""), ("PD_DOWN", 4, ""), ("PD_HERE", 5, "at the target"),
    ]),
    ("Backdrops", [
        ("BG_FLAT", 0, ""), ("BG_SKY", 1, ""), ("BG_PATTERN", 2, ""), ("BG_CAVE", 3, ""), ("BG_CIRCUIT", 4, ""),
    ]),
]


def base_of(block):
    for b in BLOCKS:
        if b[0] == block:
            return b[1]
    raise KeyError(block)


def reg_name(block, name):
    """Full name of a scalar register; short blocks keep their prefix."""
    return f"{block}_{name}" if block in ("SYS", "INP", "LED", "VID", "PAL") else name


def self_check():
    seen = {}
    last = -1
    for name, base, size, _, _ in BLOCKS:
        assert base > last, f"block {name} overlaps the previous one"
        last = base + size - 1

    def claim(addr, who):
        assert addr not in seen, f"{who} and {seen[addr]} share address 0x{addr:04X}"
        seen[addr] = who

    for blk, off, name, *_ in REGS:
        size = next(b[2] for b in BLOCKS if b[0] == blk)
        assert off < size, f"{blk}.{name} lies outside its block"
        claim(base_of(blk) + off, reg_name(blk, name))
    for name, base, count, stride, _, fields in RECORDS:
        assert len(fields) <= stride, name
        for i in range(count):
            for f, fld in enumerate(fields):
                claim(base + i * stride + f, f"{name}[{i}].{fld[0]}")
    for name, base, size, _, _ in MEMS:
        for a in range(base, base + size):
            claim(a, name)


def gen_sv():
    o = ["// GENERATED by tools/regmap.py - do not edit.",
         "`ifndef CLAWD_REGS_PKG_SV", "`define CLAWD_REGS_PKG_SV", "package regs_pkg;", ""]
    o.append("  // Block bases and sizes (word addresses)")
    for name, base, size, _, desc in BLOCKS:
        o.append(f"  localparam logic [15:0] B_{name:<8} = 16'h{base:04X};  // {size} words: {desc}")
    o += ["", "  // Scalar registers"]
    for blk, off, name, acc, rst, desc in REGS:
        o.append(f"  localparam logic [15:0] A_{reg_name(blk, name):<14} = 16'h{base_of(blk) + off:04X};  // {acc}")
    o += ["", "  // Register arrays: base, stride and field offsets"]
    for name, base, count, stride, desc, fields in RECORDS:
        o.append(f"  localparam logic [15:0] R_{name:<10} = 16'h{base:04X};  // {count} x {stride}: {desc}")
        for i, f in enumerate(fields):
            o.append(f"  localparam int F_{name}_{f[0].upper():<8} = {i};")
    o += ["", "  // Raw memories"]
    for name, base, size, acc, desc in MEMS:
        o.append(f"  localparam logic [15:0] M_{name:<8} = 16'h{base:04X};  // {size} words, {acc}")
    o += ["", "  // Shared constants"]
    for title, items in CONSTS:
        o.append(f"  // {title}")
        for n, v, d in items:
            o.append(f"  localparam int {n:<12} = {v};" + (f"  // {d}" if d else ""))
    o += ["", "endpackage", "`endif", ""]
    return "\n".join(o)


def gen_pin():
    o = ["// GENERATED by tools/regmap.py - do not edit.", ""]
    for blk, off, name, acc, rst, desc in REGS:
        o.append(f"io {reg_name(blk, name)} @ 0x{base_of(blk) + off:04X};  // {acc} {desc}")
    o.append("")
    for name, base, count, stride, desc, fields in RECORDS:
        o.append(f"record {name} @ 0x{base:04X} [{count}] stride {stride} {{ {', '.join(f[0] for f in fields)} }}  // {desc}")
    o.append("")
    for name, base, size, acc, desc in MEMS:
        o.append(f"mem {name} @ 0x{base:04X} [{size}];  // {acc} {desc}")
    for title, items in CONSTS:
        o += ["", f"// {title}"]
        for n, v, d in items:
            o.append(f"const {n} = {v};" + (f"  // {d}" if d else ""))
    o.append("")
    return "\n".join(o)


def gen_md():
    o = ["# Register map", "", "Generated by `tools/regmap.py`; do not edit. Addresses are 16-bit word addresses.", "",
         "## Blocks", "", "| Base | Words | Block | Module | Contents |", "|---|---|---|---|---|"]
    for name, base, size, mod, desc in BLOCKS:
        o.append(f"| `0x{base:04X}` | {size} | {name} | `{mod}` | {desc} |")
    o += ["", "## Registers", "", "| Address | Name | Access | Reset | Meaning |", "|---|---|---|---|---|"]
    for blk, off, name, acc, rst, desc in REGS:
        o.append(f"| `0x{base_of(blk) + off:04X}` | `{reg_name(blk, name)}` | {acc} | {rst} | {desc} |")
    o += ["", "## Register arrays"]
    for name, base, count, stride, desc, fields in RECORDS:
        o += ["", f"### `{name}[{count}]` at `0x{base:04X}`, stride {stride} - {desc}", "",
              "| Offset | Field | Access | Meaning |", "|---|---|---|---|"]
        for i, (f, acc, d) in enumerate(fields):
            o.append(f"| +{i} | `{f}` | {acc} | {d} |")
    o += ["", "## Memories", "", "| Base | Words | Name | Access | Contents |", "|---|---|---|---|---|"]
    for name, base, size, acc, desc in MEMS:
        o.append(f"| `0x{base:04X}` | {size} | `{name}` | {acc} | {desc} |")
    o += ["", "## Constants"]
    for title, items in CONSTS:
        o += ["", f"**{title}**", "", "| Name | Value | Meaning |", "|---|---|---|"]
        for n, v, d in items:
            o.append(f"| `{n}` | {v} | {d} |")
    o.append("")
    return "\n".join(o)


OUTPUTS = [("rtl/gen/regs_pkg.sv", gen_sv), ("game/gen/regs.pin", gen_pin), ("docs/spec/REGISTERS.md", gen_md)]


def main():
    self_check()
    check = "--check" in sys.argv
    stale = []
    for rel, fn in OUTPUTS:
        path = os.path.join(ROOT, rel)
        text = fn()
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        if old == text:
            continue
        if check:
            stale.append(rel)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            print("wrote", rel)
    if stale:
        sys.exit("stale generated files: " + ", ".join(stale))


if __name__ == "__main__":
    main()
