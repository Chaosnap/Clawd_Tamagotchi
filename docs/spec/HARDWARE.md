# CLAWD.OS hardware specification

This is the contract between the RTL modules, the Pinch compiler and the game scripts.
Addresses and bit positions live in `tools/regmap.py` (→ `rtl/gen/regs_pkg.sv`, `REGISTERS.md`);
the instruction set lives in `tools/isa.py` (→ `rtl/gen/isa_pkg.sv`, `ISA_TABLE.md`).
If this text and a generated table disagree, the generated table wins.

## 1. The machine in one page

```
             UART bytes                                                    UART bytes
 keyboard ──▶ term_input ─▶ input_ctrl ─┐                         ┌──────▶ terminal
 buttons, switches ────────▶            │                         │
                                        ▼                         │
  tick 30 Hz ─▶ sys_ctrl ──▶ entity_engine ─▶ claw_core ─▶ compositor ─▶ term_engine
                   │         physics, anim,    32 hardware   tiles,       windows, diff,
                   │         collisions        threads       sprites,     ANSI encoder
                   │                           (scripts)     light
                   └────────▶ particle_engine, life_engine, ca_engine, palette_engine, path_engine
                              (run at the same time as the threads)
```

* **Hybrid architecture.** Everything that is simple and repeated thousands of times per tick is a
  dedicated engine with its own block RAM. Everything that is a decision (what an NPC wants, what a
  menu does, the rules of a mini game) is a script on `claw_core`, a 32-thread barrel processor.
  Each NPC owns a hardware thread, so NPC minds really run side by side.
* **One clock** (`clk`, 80 MHz by default), one synchronous active-high reset (`rst`).
* **One tick** is 1/30 s. The whole world is simulated every tick whether or not a terminal is
  connected. Rendering runs as fast as the UART allows, at most once per tick.

### Tick sequence (module `sys_ctrl`)

1. `tick` → `ent_start`. The entity engine moves and animates all entities. No thread runs yet.
2. When it is done: `cpu_tick` wakes the sleeping threads and `eng_start` starts the particle, life,
   CA and palette engines. All of these run in parallel.
3. When all threads sleep again and the engines are idle, the state of the world is stable.
4. If a terminal is present, rendering is enabled and the previous scan has finished:
   `comp_start`. The compositor paints the back buffer (under 1 ms).
5. `scan_start`. `term_engine` compares the back buffer with what the terminal shows and sends the
   difference. This takes as long as the UART needs, while the next ticks are already simulated.

Steps 1-3 and step 4 never overlap, so the compositor always sees a consistent world.

### Start and restart

The FPGA is ready about 0.4 s after power-on. `rst` is active while the clock generator has not locked, and for 127 clocks after the red RESET button was used (`reset_button`).

The line of the RESET button is also the DTR line of the USB serial port as long as jumper JP2 is in. A terminal program pulls it low when it opens the port, and some hold it low for the whole session.
So the line itself is not a reset: the world restarts only when the line goes high again after 0.05 to 1.7 seconds. A press of the button is that long. Opening a terminal, or closing one after a while, is not, so the world goes on.

## 2. RTL rules (apply to every module)

* SystemVerilog, synthesizable by Vivado 2024.1 and accepted by Verilator 5 and Icarus 13.
  `logic`, `always_ff`, `always_comb`, packed structs, packages and generate loops are fine.
  Not allowed: interfaces, classes, streaming operators, `inside`, latches, hierarchical references,
  unpacked struct ports, delays, tristates, gated or derived clocks, `initial` in logic other than
  memory initialisation and register power-up values.
* No `` `default_nettype none ``: Vivado then wants `input wire logic` for every port. `sim/lint.sh` treats undeclared names as errors instead.
* **Never change a port list.** The skeletons in `rtl/` define them. If a port is really wrong, say so
  in the final report instead of editing it.
* Memories only through `rtl/common/` (`ram_sdp`, `ram_tdp`, `lutram`, `ram_banked`, `rom_banked`,
  `fifo_sync`) or, inside a module, through the same coding pattern. Never reset a memory array.
* Aim for 100 MHz on an Artix-7 -1: at most about 7 LUT levels between registers, no multiplication
  followed by logic in one cycle, block RAM outputs registered (latency 2), no combinational path from
  a module input to a module output unless this document says so.
* Multiplications wider than 6x6 use a registered DSP pattern (`a_q <= a; b_q <= b; p <= a_q*b_q`).
* Icarus quirks: no named assignment patterns (`'{x: ...}`) for packed structs, use concatenations; list all source files
  on its command line, never use `-y` (it then loses package constants); no variables with initialisers inside `always` blocks; no `?:` in assignments to enum variables (use if/else).
* A module may be split into parts named `<module>_<part>.sv` in the same directory. `sim/lint.sh <module>` must report `ok`.
* No clock-domain crossings inside `clawd_core`. Asynchronous pins are synchronised in `rtl/io`.
* Signed values are declared `signed`; mixed expressions use explicit `$signed` / width casts.
* `verilator --lint-only -Wall` must be clean. A local `lint_off` needs a comment with the reason.

## 3. Bus

`bus_t {we, re, addr[15:0], wdata[15:0]}` is driven by `claw_core`, already registered, and reaches
every module. A module decodes its own block.

* Write: `we` is high for one cycle. The write must be accepted in that cycle. No wait states.
* Read: `re` is high for one cycle at time T. The addressed module drives `rdata` during cycle
  **T+3** (`BUS_LAT` = 3: three registers after `bus`) and drives **zero in every other cycle**.
  The core ORs all `rdata` outputs, so a module that is not addressed must output zero.
* Reads and writes may arrive in every cycle, back to back. `we` and `re` are never high together.
* Reading an unused address inside a block returns 0.

**Handshakes.** `start` and `draw` are one-clock pulses, never given while the module is busy. `busy` / `draw_busy` is a registered
output that is high from the clock after the pulse until the work is complete, including everything still in pipelines (RAM writes, plots).
`plot.valid` is never high while `draw_busy` is low. An operation with nothing to do may keep `busy` high for a single clock.

**Reset values.** Registers reset to the value in `REGISTERS.md`; array registers without a listed value reset to 0. Tables that live in
RAM are not reset: at power-up they hold their `.mem` image, or 0; after the RESET button they keep their contents. The start-up code of the compiler therefore stores
every global again, and `main()` clears the entity table, the emitters and the creatures before it starts other threads.

**Ownership.** Addresses 0x1430..0x1436 lie in the SYS block but belong to `entity_engine`; `path_engine` and `compositor` snoop the writes they need
(`SYS_LADDER_LO/HI`, `PAL_UNLIT0..3`) and never drive `rdata` for them.

## 4. Shared formats

| Item | Format |
|---|---|
| Palette index (8 bits) | `{level[1:0], colour[5:0]}`: 64 base colours at 4 light levels |
| World cell | `{attr[15:14], sub-palette[13:10], tile[9:0]}`; tile 0 is empty |
| Tile graphics | 8 rows of 32 bits, 4 bits per pixel, leftmost pixel in bits 31..28; tile t starts at graphics row `t*8` |
| Sprite graphics | width in 8-pixel words `ww`; word k of line j is graphics row `base + j*ww + k`; frame n starts at `base + n*ww*height` |
| Pixel value 0 | transparent; values 1..15 go through sub-palette `pal`: `colour = SUBPAL[pal*16 + v]` |
| World pixel coordinates | signed 12 bits |
| `mapdesc_t` | `{base[13:0], wrap, h[6:0], w[7:0]}` in tiles |
| `plot_t` | `{valid, x[11:0], y[11:0], colour[5:0]}`, world pixels; the compositor subtracts the camera and clips |
| Sub-palettes | 0..15 belong to tiles, 16..31 to sprites |

**Wrapping maps** (`wrap` = 1) are 64 or 128 tiles wide (W = 512 or 1024 px). On them every screen x (left edge of a sprite, plot, light centre, distance of a particle from the view) is
`((world_x - cam_x + 176) mod W) - 176`; SCREEN entities skip this. Tile columns are taken modulo the width. Scripts never reduce the camera or entity positions, they let them run on through their 12 and 11 bits.

Hardwired colour numbers: 0 ink, 47 white, 48..52 sky from top to horizon, 53 far hills, 54 near
hills, 55 stars. By default colours 47..55 and 60..63 ignore ambient light (`PAL_UNLIT*`). All other colours belong to the artists (`assets/palette.py`).

**Bayer matrix** used everywhere for dithering, `bayer(x,y)` with `x[1:0]`, `y[1:0]`:

```
        x=0  1  2  3
  y=0 :   0  8  2 10
  y=1 :  12  4 14  6
  y=2 :   3 11  1  9
  y=3 :  15  7 13  5
```

**hash8x(x, y)**, a cheap hash for textures (combinational, no multiplier); 16-bit inputs:
`a = x ^ {y[8:0], y[15:9]}; b = a + {a[12:0], 3'b0}; c = b ^ (b >> 5); d = c + {c[11:0], 4'b0}; e = d ^ (d >> 7)`; the 16-bit result is `e`.
It is provided as `clawd_pkg::hash8x`. Pipeline it where timing needs it.

## 5. `claw_core`: 32 hardware threads

Barrel processor. Clock cycle c issues an instruction of thread `c mod 32`. A thread has at most one
instruction in flight, so there are no hazards, no forwarding and no stalls: 32 threads x 1
instruction per 32 clocks. The pipeline may use up to 30 stages, so long operations (division,
multiplication, bus reads) are simply fully pipelined.

State per thread: `pc` (15 bits), TOS (16), data stack below TOS (15 x 16, LUT RAM with two read
ports so that an instruction can pop two and refill TOS), return stack (16 x 15), 64 thread-local words
(block RAM), run state {HALTED, RUN, SLEEP} and wake time.

* Instruction encoding and exact results: `tools/isa.py`. The Python functions there (`hash16`,
  `noise8`, `SIN_TABLE`) are the reference; RTL must match bit for bit.
* Code: `rom_banked` "code", 18 bits wide, `CODE_K` x 1024 words, two read ports
  (instruction fetch, `LDC`). Conditional jumps stay in the same 16K words (they keep bit 14 of the pc), so the compiler never lays a function across that border.
  `LDC` from 0x7000..0x7FFF reads data RAM word a - 0x7000 instead, and `LDC` from 0x6000..0x67FF the spare bits of the picture memory
  (`x_addr`, answer on `x_data` 3 clocks later, section 12), so the compiler puts tables and strings wherever there is room.
* Data space: addresses below 0x1000 are the data RAM inside the core (4096 x 16, initialised from
  `data.mem`). All others go out on `bus`; `bus_rdata` is valid **4 cycles** after the cycle in which
  `bus.re` is high (3 in the module plus the OR register). `LDE`/`STE` access `0x1000 + e*16 + aux[3:0]`
  with `e` masked to 6 bits.
* Reset: all threads HALTED except thread 0, which runs from address 0 with an empty stack.
* `now` is a 16-bit counter that increments on `tick`. `n` is signed; values below 1 count as 1. `WAIT n` puts the thread to sleep until
  `now` has advanced by n: it wakes when `(now - wake)` as a signed number is ≥ 0. The
  instruction after WAIT executes after waking.
* `SPAWN`/`KILL` cannot touch another thread's state directly because that thread may have an
  instruction in flight. They post a request {tid, kill, pc, arg}; when the barrel reaches that
  thread's slot the request is applied (stacks emptied, TOS = arg, state RUN or HALTED). If a request
  is already pending the instruction repeats itself in the next round (pc and stack unchanged).
  A thread may spawn or kill itself; the request then takes effect at its own next slot.
* `idle` = no thread is in state RUN and no request is pending, registered. After `tick`, `idle` is
  only meaningful once every due thread has had a slot; `sys_ctrl` waits 80 cycles before looking.
* `RND` returns 16 bits of a generator private to the core (32-bit LFSR or xorshift, seeded by
  reset, additionally mixed with `rng`). `RNDN` multiplies those 16 bits.
* `LOCK`/`UNLK`: one lock for the whole core, for read-modify-write sequences on words that several threads change. The owner may nest it up to 7 deep. `LOCK` repeats itself while another thread
  holds the lock; a thread that halts or is killed loses it. The compiler inserts the pair where it is needed (PINCH.md).
* `CALLI` with bit 14 of the address set jumps instead of calling; that is how the compiler builds tail calls and jump tables. `JZ` with bit 14 of its operand set jumps if the value is not 0.
* An instruction that repeats itself (`LOCK`, `SPAWN`, `KILL`) keeps pc and stacks as they are and is issued again 32 clocks later.
* `DBG v` pulses `dbg_valid` with thread number and value.
* For the simulator (`` `ifdef VERILATOR ``) there is a back door to the data space: `sim_re`, `sim_we`, `sim_addr`, `sim_wdata`, answers on `dram_q` and `bus_rdata`. It may only be used while the machine is idle.
* In simulation (`` `ifndef SYNTHESIS ``) the core reports stack overflow/underflow, return-stack
  overflow/underflow, a fetch beyond the fitted code and data-RAM reads of X with `$display("CLAW ...")`
  and stops the simulation with `$fatal` for the first four.

Resource goal: 1800 LUT, 2 DSP + 7 for NOISE/HASH, 2 RAMB36 besides code and data.

## 6. `world_mem`: tile RAM and map table

* `WORLD_K` x 1024 x 16 bits. Port A: bus (0x4000...). Port B: read-only port shared by `NCLI` = 4 clients:
  0 compositor, 1 entity engine, 2 particle engine, 3 path engine; lower number wins.
* Client protocol: hold `req[i]` and `addr[i]` until `gnt[i]` (combinational, same cycle). A client may
  keep `req` high for back-to-back reads. `rvalid[i]` pulses 3 cycles after the grant with the data on
  the shared `rd`. Responses come in request order. Addresses beyond the fitted RAM read 0.
* `MAPTAB`: 16 descriptors in LUT RAM, written by the bus, readable by the bus, plus `NCLI`
  combinational read ports (`mt_id[i]` → `mt[i]`) in the same client order.

## 7. `entity_engine`: motion, animation, contacts, overlaps

Runs once per tick over 64 entities, using port B of `entity_ram` (2 cycles latency). Skips entities
without `EF_ACTIVE`. Budget: 12 000 clocks including the overlap matrix (worst case measured: 9863).
Reference model, exact to the bit: `tb/ref/motion.py`.

**Coordinates.** `x` = centre, `y` = feet line, signed 10.5. Pixel positions `px = x>>>5`,
`py = y>>>5`. The body covers columns `px-hw .. px+hw-1` and rows `py-hh .. py-1`; row `py` is the
first row below the feet. A body standing on a tile whose top is row 80 has `py = 80`.

**Animation** (always, also when `freeze` is set). If `actl[7]` (restart) is set: frame = 0, timer = 0,
finished = 0, clear the bit, done for this tick. Otherwise by mode: LOOP: timer+1; when it exceeds
ticks-per-frame-1 the timer clears and the frame advances, wrapping after the last frame. ONCE: same but
stops on the last frame and sets `ast[15]`. PINGPONG: runs up and down without repeating the end frames
(`ast[9]` = direction). HOLD: frame = `actl[11:8]`.

**Motion** (skipped when `freeze`), only with `EF_PHYS`, in this order:

1. `EF_GRAV`: `vy = min(vy + GRAV, VMAX)`. If the last contact had `EC_WATER`, use `GRAV>>2` and
   `VMAX>>2` instead.
2. Contacts are recomputed from zero.
3. Horizontal: `nx = x + vx`. With `EF_TILE`, test the leading edge column (`npx+hw-1` moving right,
   `npx-hw` moving left; no test when vx = 0) at the rows `py-1`, `py-1-8`, ... down to `py-hh`, always including
   `py-hh`. If any of them is solid:
   * with `EF_STEP`, last contact `EC_GROUND`, and only tiles in the lowest tile row of the body hit:
     when the tile row above the obstacle is free for the whole body, set `py` to the top of the obstacle and accept `nx`;
   * otherwise place the body against the tile edge, set `EC_LEFT`/`EC_RIGHT` and `vx = 0`
     (`EF_BOUNCE`: `vx = -(vx>>>1)`).
   Without `wrap`, the body is also kept inside `0 .. map width` and the matching contact bit is set.
   With `wrap`, x is left alone and tile columns are taken modulo the map width.
4. Vertical: `ny = y + vy`. Falling (`vy >= 0`): look at row `npy` under the columns `npx-hw+1` and
   `npx+hw-2` (or `npx` if `hw` < 2). A solid tile, or a platform tile whose top is `>= py` (the feet were not below its top),
   stops the fall: `npy` = tile top, fraction = 0, `EC_GROUND`, `vy = 0` (`EF_BOUNCE`: `-(vy>>>1)` when `vy > 32`).
   A tile row at or below the map height is empty. Rising: look at row `npy-hh` under the same columns; a solid tile
   puts the head below it, sets `EC_CEIL` and `vy = 0`. Rows above the map are empty.
   `EF_TILE` clear: no tests, no contacts.
5. `EC_WATER` if the tile index at (`px`, `py - hh/2`) lies in WATER_LO..WATER_HI, `EC_LADDER` likewise.
   `contact[15:6]` = tile index under the feet centre.
6. Ground friction: with `EC_GROUND` and attr bit 15 set, move `vx` towards 0 by `FRIC`.
7. `EF_AUTOFACE`: `vx < 0` sets `EF_FLIPX`, `vx > 0` clears it.

Limits: horizontal speed and upward speed at most 255 (8 px per tick), downward 224, so that nothing jumps over a tile; a `VMAX` above 224 counts as 224. Half sizes of 0 count as 1.
A body placed against the left side of a tile gets the fraction 31. `y` saturates at the ends of its range. Maps that do not wrap are at most 127 tiles wide, wrapping ones 64 or 128.

Only changed words are written back; `flags` is written only by step 7 and must not lose bits a script
set (scripts sleep during this phase, so read-modify-write is safe).

**Overlap matrix.** After all entities moved: for every pair (i, j), i≠j, both `EF_ACTIVE` and
`EF_SENSE`, on the same map, `HIT[i][j]` = boxes overlap (on wrapping maps the shorter way round counts). Read through the bus at `HIT`; the update is finished before
scripts run, so they never see a half-written matrix.

The module also implements the physics constants `SYS_GRAV .. SYS_LADDER_HI`.

## 8. `particle_engine`

`N_PART` (default 512) particles in block RAM: `x`,`y` signed 12.4 px, `vx`,`vy` signed 8 bits in 1/16 px per
tick, `life` 8 bits, `type` 4 bits. Life 0 = free slot. Budget: 8 clocks per particle (512 particles on the move: 7345 clocks for update and tiles).
Reference model: `tb/ref/particles.py`.

**Update**, once per `start`, slot by slot (skipped when `freeze`; spawning also stops):

* Free slot: if a spawn is due, fill it.
* Live slot: `life -= 1`. `vy += (gravity + r4) >>> 4` with `r4` = 4 random bits. Every shift of a speed rounds like this, up or down at random
  with the right average, `(v + random below 2^n) >>> n`: plain shifts would make all particles drift to the upper left. Wind on: `vx += (WIND - vx) >>> shift`. Turbulence n>0: add a random number of average 0,
  `random below 2^n - 2^(n-1) + random bit`, to vx, and half of another one to vy. Drag n>0: `v -= v >>> n` on both. Velocities saturate at ±127.
  Then move. If the type reacts to tiles, look up the tile at the new position in map `view.map`: solid tiles, and platform tiles when `vy > 0`, count as hit.
  Mode 1: become type `hit[5:2]` with life 6, `vy = -8`, `vx` random in [-8,7]; if that field is 0 the particle dies. Mode 2:
  return to the old position, `vy = -(vy>>>1)`, `vx = vx - (vx>>>2)`; if `|vy| < 4` it sticks. Mode 3: return to the old position, both velocities 0.
* A particle more than 64 px left, right or above, or more than 32 px below the view, dies.

**Emitters.** 16 emitters. Each tick, an enabled emitter adds `rate` (8.8) to its accumulator and owes the integer part; a non-zero burst
count is added once and the field cleared. A spawn: `x = ex + rnd*w/256`, `y = ey + rnd*h/256` (screen-relative
emitters add the camera), `vx = base + random of average 0` as above (n = 0: none), same for vy, `life = life + random below 2^n`, minimum 1, saturating.
Debts are served round-robin in one pass over the pool; what is left counts into PDROP and is forgotten.

**Draw**, on `draw`: emit the pixels of every live particle as `plot_t` (one per cycle, no back-pressure).
Shape: 0 one pixel; 1 two pixels tall; 2 two wide; 3 2x2; 4 plus sign (5 pixels); 5 four pixels tall; 6 three pixels slanted against
the wind direction (`vx` sign); 7 one pixel, drawn only when `life[1]`. Twinkle: skip when `(life ^ slot)[2:1] == 0`. Colour: `s = life >> age shift`; s = 0 → oldest colour, 1 → next,
2 → third, ≥3 → newest.

While the pool is being wiped (PRESET) a `draw` is ignored and `draw_busy` stays low.

## 9. `life_engine`: artificial life

`N_LIFE` (default 384, up to 512) creatures, one 72-bit word each:
`{energy[7:0], genome[11:0], map[3:0], species[2:0], vy[7:0], vx[7:0], y[13:0], x[14:0]}`; x is unsigned 11.4 px, y unsigned 10.4 px.
A free slot has energy 0. Creatures on all maps are simulated, not only the visible ones. Budget: 24 clocks per creature (measured: 15 922 clocks
for 384 creatures). Reference model: `tb/ref/life.py`.

Genome: `[2:0]` hue, `[4:3]` speed (+0..3/8 of the species maximum), `[6:5]` senses (radius bonus), `[8:7]` thrift (eats less often),
`[9]` night owl (swaps day and night activity), `[11:10]` size.

**Update** once per `start` (skipped when `freeze`), for each living creature whose species is on:

1. Active if its day/night flags match `LCTL.night` (xor night-owl gene). Inactive creatures neither move, eat nor are drawn.
2. Steering, added to v: random wander of average 0 on both axes (with probability 1/4, so paths are smooth);
   `LS_SCHOOL`: `(mean position - position) >>> (cohesion shift + 4)` clamped to ±3 and `(mean velocity - v) >>> alignment shift`; a school whose member is slower than half its top speed is pushed on;
   attractors on the same map whose species mask matches and with `|dx|+|dy| < radius + 8*senses`: ±gain towards it (away if repel) on each axis.
3. Clamp |vx|, |vy| to the maximum speed (vy to half of it for fish-like schooling species). `LS_GROUND`: vy = 0 and y = habitat bottom.
4. Move; at a habitat edge clamp the position and reverse that velocity.
5. Species means (position and velocity) are running averages, `mean += (value - mean) / 32` for each visited member of the species, kept with five more bits so that nothing is lost.
6. Ecology (`LS_ECO` and `LCTL.eco`), only every 32 ticks per creature, staggered by slot number: `energy -= 1`
   (thrift gene n: only with probability 4/(4+n)). If `VEG[map*128 + tile column]` vegetation ≥ 8 and energy < 200: vegetation -= 4, energy += 6.
   Energy 0 → death. Energy > 160 and species below its population limit and a free slot exists: birth, energy split in half, child placed at the parent,
   each genome bit flipped with probability 1/16.
7. Lifetime is unlimited; population is bounded by food and by `home[15:8]`.

**Services** (results valid after the update): spawn queue (LSPAWN; `LSG` = 0xFFFF gives random genomes; energy 100; positions
scattered ±16 px), kill, clear, nearest-creature query with species mask and map, population counters, births, deaths.
LSPAWN, LKILL and LCLEAR may be written at any time; 4 LSPAWN and one of each other can wait. An update serves what was waiting when it began, clears and kills first.
A free slot found in one update may be used in the next one, so that a creature can breed wherever there is room.

**Draw** on `draw`: creatures of the visible map as pixel forms, 8 x 4 pixels, 2 bits per pixel, from the pattern ROM `life_forms.mem`: 32 x 64 bits, index `{form[3:0], phase}`, pixel (x, y) = bits `[63-16*y-2*x -: 2]`, mirrored when `vx < 0`, phase = `tick[2]` (moving) else 0.
Pixel value 1 = hue colour `HUETAB[hue]`, 2 = second colour, 3 = third colour. `LS_GLOW`: drawn only while `hash8x(slot, tick>>4)[1:0] == 0`.
Emit `plot_t`, one pixel per cycle.

VEG is a true dual-port RAM: scripts grow the plants, this engine eats them. Maps 8..15 have no vegetation (treat it as 0, never alias).

## 10. `ca_engine`: falling-sand automaton

160 x 96 cells, 4 bits each, in four block-RAM banks selected by `{y[0], x[0]}`, so any 2 x 2 block can be read and
written in one cycle. One generation visits all blocks (up to 3969 clocks, pipelined). The offset (x, y) of the block grid walks through (0,0), (1,1),
(1,0), (0,1) from generation to generation; cells outside the grid count as WALL. `CACTL[3:0]` generations run per `start` (none when `freeze`).
Reference model: `tb/ref/sand.py`.

**Rule 0, materials.** Each block (a b / c d) with a few random bits goes through three pipelined steps:

1. *Reactions* on one randomly chosen neighbour pair of the block (a-b, c-d, a-c or b-d), either order:

   | Pair | Result (probability) |
   |---|---|
   | FIRE + PLANT / WOOD / OIL | both FIRE (1/2, 1/4, 1) |
   | FIRE + POWDER | both FIRE (1) |
   | FIRE + WATER | EMPTY + STEAM (1) |
   | FIRE + ICE | WATER + EMPTY (1/2) |
   | FIRE + EMPTY | SMOKE + EMPTY (1/16); FIRE alone therefore burns out |
   | LAVA + WATER | WALL + STEAM (1) |
   | LAVA + ICE | WALL + WATER (1) |
   | LAVA + SAND | LAVA + WALL (1/64), glass |
   | LAVA + PLANT / WOOD / OIL / POWDER | LAVA + FIRE (1/2) |
   | WATER + PLANT | PLANT + PLANT (1/16) |
   | WATER + SEED | PLANT + WATER (1/8) |
   | WATER + ICE | ICE + ICE (1/128) |
   | ACID + anything except EMPTY, ACID, WATER | EMPTY + EMPTY (1/4), not with cells outside the grid |
   | ACID + WATER | WATER + WATER (1/16) |
   | SPRING + EMPTY | SPRING + WATER (1/4) |
   | SMOKE + EMPTY | EMPTY + EMPTY (1/32) |
   | STEAM + EMPTY | EMPTY + EMPTY (1/64) |
   | STEAM + WALL | WATER + WALL (1/64) |

2. *Gravity.* Density: SMOKE, STEAM, FIRE 0; EMPTY 1; OIL 2; WATER 3; ACID 4; LAVA 5; SEED 6; POWDER 7; SAND 8. WALL, PLANT, WOOD, ICE, SPRING never move.
   For each column: if both cells can move and the upper is denser, swap them (LAVA and OIL only with probability 1/2).
   FIRE takes part in steps 2 and 3 only with probability 1/8, one coin per block, so that flames stay with their fuel.
3. *Sliding.* If no swap happened in step 2: a mobile upper cell denser than the cell diagonally below swaps with it (probability 1/2), but only past a mobile neighbour,
   so nothing squeezes through the corner of two walls. If nothing moved, the two cells of the lower row change places when both are mobile and the denser one is a liquid,
   otherwise those of the upper row when the lighter one is a gas: liquids level out, smoke spreads under a ceiling.

**Rule 1, Critters.** A world without gravity in which nothing is lost: a reversible automaton (Margolus' "Critters", written so that empty space stays empty). Blocks containing WALL do not change.
Two cells in a block change places with the two gaps (up and down if they lie side by side, else left and right). A block with three cells makes half a turn at offset (0,0), one with a single cell at offset (1,1).
Everything else stays. Only these two offsets alternate. Cells keep their material; small groups fly straight on ("gliders") and bounce off the walls.

**Commands** (CACMD) go into a queue 16 deep together with the parameters that were set at that moment; `CASTAT.b0` stays high while any is waiting or running, `b1` = queue full (further commands are lost).
What was queued before a `start` runs before its generations. Random fill uses the probability in `CAMAT[15:8]` (255 = always). The round brush covers `dx²+dy² <= r²`, r = `CAW[4:0]`.

**Draw** on `draw` when `CACTL.b5`: plot every non-empty cell at (`CAOX`+x, `CAOY`+y) in `MATCOL[m]` colour A or B, chosen by `hash8x(x,y)[0]`; for FIRE and LAVA
the choice also depends on `tick[2]`.

`CACOUNT` is the number of cells of material `CACSEL` found by the last complete pass over the grid (generation or draw pass).

## 11. `path_engine`

Two flow fields of 32 x 32 tiles (parameter `FIELDS`: 2 or 4). A field is computed by breadth-first search from the target tile, so that any number of entities can look up
"which way from here" with one read. A field takes at most 13 000 clocks; queued fields are served in turn, lowest priority on the world port. Reference model: `tb/ref/flow.py`.

Passable cells: mode 0 (fly) every cell whose attribute is not SOLID; mode 1 (walk) non-solid cells that are at most 2 cells above a solid or platform
tile, or on a ladder tile range (`LADDER_LO..HI`, snooped from the bus); mode 2 (dig) every cell. Cells outside the map or window are blocked.
Neighbours: 4-connected. `PFIELD` value: direction from this cell towards the target, distance in steps (saturating at 63). Unreachable cells read 0, the target reads PD_HERE;
it starts the search even if it is itself blocked or hangs in the air. A target outside the window leaves the whole field at 0.
The fields are double buffered: while a field is recomputed readers see the old one, and it changes all at once. The queue of the search holds 256 cells in LUT RAM; the longest ever seen is 126.

## 12. `compositor`

Paints the 160 x 96 back buffer. Registers: VID, LIGHT, SUBPAL, HILLS; it also snoops PAL_UNLIT0..3. On `start` it latches the camera, map and
layer registers, then runs these passes; a pass whose layer bit is off is skipped (without b0 the view is filled with colour 0):

1. backdrop (b0) 2. entities of layer SKY (b3), and if there were any on a SKY backdrop, its hills and ground once more, so that sun and clouds stand behind them 3. tiles whose attribute is not FRONT (b1) 4. `ca_draw` stream (b2) 5. entities MAIN (b3)
6. FRONT tiles (b4) 7. entities FRONT (b3) 8. `life_draw` (b5) 9. `part_draw` (b6) 10. lighting (b7) 11. entities HUD (b8).

Budget: 200 000 clocks, 2.5 ms (longest frame among 192 random ones: 136 599 clocks; a normal scene takes about half). Reference model: `tb/ref/compose.py`, which also draws previews of assets.
The work is shared by `compositor` (registers, passes, entity and tile lists, pixel pipeline), `compositor_blit` (tiles, sprites, rectangles, pose), `compositor_back` (backdrops) and `compositor_light` (light units).
Every pass writes light level 3; the lighting pass lowers it.

**Picture memory** (`compositor_gfx`, parameter `GFX_K`: 14 to 16 times 1024 words). A word holds eight pixels of 4 bits, the leftmost in the top bits. It consists of four banks of 4096 words, the last one may be smaller.
Block RAM is 36 bits wide here, pictures need 32. The four spare bits of all banks at the same address, bank 3 on top, form one 16-bit word of a second, read-only memory with a port of its own (`x_addr`, `x_data` 3 clocks later):
2048 words of constants for the scripts (`LDC` 0x6000..0x67FF), with 14K words at no cost at all. Above address 2047 bank 3 has ended and bits 15..12 read 0.

The back buffer is two memories, one for even and one for odd pixel rows, 8192 x 8 each (address `row*160 + x`, row = 0..47), so that a terminal cell
(two pixels) is read at once: `bb_data = {top[7:0], bottom[7:0]}`, 2 cycles after `bb_addr`. While `busy` is low the read port belongs to `term_engine`.

**Blitter.** One datapath draws tiles and sprites: fetch a 32-bit graphics word, look up eight 4-bit pixels in the sub-palette, write one pixel per cycle with
clipping. Options per blit: size, flip x/y, ghost (skip pixels with `x[0]^y[0]` = 1), white (all opaque pixels colour 47), double size, solid rectangle.

**Entities** are drawn in index order (later ones on top). Conditions: ACTIVE, not HIDE, matching layer, and `attr.map` equals the visible map or EF_SCREEN is set.
Frame shown: `HOLD` mode: `actl[11:8]`; otherwise 0 while the restart bit `actl[7]` is set, else `ast[3:0]`. So a script can change the picture at any time without a wrong frame in between.
Screen position: `left = px - w/2 - cam_x`, `top = py - h - cam_y` with w, h the drawn size (doubled for X2); SCREEN entities skip the camera. A width or height of 0 draws nothing.
Sub-palettes and hills start with the contents of `vidtab.mem` (ASSETS.md) and can be changed at any time.
GHOST skips pixels whose world coordinates (screen coordinates for SCREEN entities) satisfy `(x ^ y)[0] = 1`. Rectangles honour GHOST and WHITE and ignore flips, X2 and pose: colour `gfx[5:0]`, width `shape[15:8]`, height `shape[7:0]`.
With `attr.b11` and the contact bit `EC_GROUND` a shadow comes first: a ghost rectangle of colour 0, one row high, on the feet line `py`, columns `px - 3w/8 .. px + 3w/8 - 1`.

**Pose.** The entity word `pose` = {split row q (5 bits), stretch k (-4..3), sway s (-8..7), tilt t (-8..7)} deforms a sprite while it is drawn, so that every character can breathe, squash, lean and sway without extra pictures.
`tools/pixart.py: posed()` is the reference. All numbers are source pixels, before doubling and mirroring; >>> rounds down:

* *Stretch.* The drawn height is `H = h + k`; the feet line stays. k > 0 repeats source row q k times, k < 0 leaves out the rows `q+k+1 .. q`.
* *Sway.* Row L (0 = top) of the H drawn rows moves right by `(s * (H-1-L)) >>> 4`: the feet stand still, the head moves.
* *Tilt.* Pixels of source rows `0..q` move down by `(t * (c - w/2)) >>> 4`, c = source column; t > 0 turns clockwise. Rows below q (the legs) stay on the ground. If t ≠ 0 and row q+1 exists, that row is also drawn on the |t| rows above
  its place, before the upper part, so that no gap opens between the body and its legs.
* Rows are drawn from the bottom to the top, so the upper part covers the lower one. FLIPX and FLIPY mirror the finished picture inside its w x H box.

**Tiles.** Map cell of screen pixel: `(cam_x + x)/8`, modulo the width on wrapping maps; cells outside the map are empty.

**Backdrop**, `wx = x + cam_x`, `wy = y + cam_y`, all shifts arithmetic:

* 0 FLAT: colour `BGA[5:0]`.
* 1 SKY: `d = BGA[7:0] - wy` (height above the horizon, at most 511). d ≤ 0: colour 54. `d <= near` with `near = HILLS[((x + (cam_x>>>1))>>1) & 255][15:8]`: colour 54, or the rim colour `BGC[5:0]` if `d == near` and `BGC[15]`.
  Else `d <= far` with `far = HILLS[((x + (cam_x>>>2))>>1) & 255][7:0]`: colour 53, rim `BGC[11:6]` if `d == far` and `BGC[15]`. Else sky: `v = (d * BGB[7:0]) >> 4`; `band = (v + bayer(wx,wy)) >> 4`, clamped to 4; colour `52 - band`.
  Star: `h = hash8x((x + (cam_x>>>3)) & 255, wy)`; if `h[15:8] == 0`, `h[7:0] < STARS` and band ≥ 1: colour 55.
* 2 PATTERN: a 16 x 16 pattern of four tiles in the order top-left, top-right, bottom-left, bottom-right, repeated over the world: cell `BGA` for `wy < BGC[7:0]`, cell `BGB` below. The first tile number and sub-palette
  come from the cell value, the other three follow. Transparent pixels show colour 0.
* 3 CAVE: `cx = wx`, `cy = wy`, or with `BGC[15]` half-speed parallax `cx = x + (cam_x>>>1)`, `cy = y + (cam_y>>>1)` (prettier, but costs bytes while scrolling). If `hash8x(cx>>3, cy>>2)[7:0] < BGB[15:8]` colour `BGC[5:0]`; else if `hash8x(cx, cy)[7:0] < BGB[7:0]` colour `BGA[11:6]`; else `BGA[5:0]`.
* 4 CIRCUIT: `cx`, `cy` as for CAVE; `h = hash8x(cx>>4, cy>>4)`, `lx = cx[3:0]`, `ly = cy[3:0]`. Trace pixels by `h[1:0]`: 0: `ly==8`; 1: `lx==8`; 2: `(ly==8 && lx<=8) || (lx==8 && ly>=8)`; 3: `ly==8`, or lx and ly both in 6..10.
  On a trace: `h[2]` ? colour `BGB[5:0] + (((lx+ly)>>2)&3)` : colour `BGA[11:6]`. Elsewhere colour `BGA[5:0]`.

**Lighting.** Eight light units work in parallel, one terminal cell per clock. For a cell at column x and pixel row y (the even row): `I_i = clamp((r_i² - dx² - dy²) >> shift_i, 0, 63)` with world coordinates, `r_i = max(0, radius - (hash8x(tick_cnt >> 3, i) & (2^flicker - 1)))`
(flicker 0 = steady). Lights whose centre is more than 256 px outside the view are ignored. `total = min(63, AMBIENT + sum I_i)`. The level of each of the two pixels is `min(3, (total + bayer(wx, wy)) >> 4)` with the world coordinates of that pixel; colours in the UNLIT mask get level 3.
Scripts keep `VID_AMBIENT` at 0, 16, 32 or 48: other values dither the whole screen and cost three times as many bytes; dusk and dawn change the `LVL` tables gradually and step AMBIENT when the next level looks the same.
Dither patterns are tied to the world, not to the screen: when the camera moves, the terminal scrolls its own content and an unchanged pattern costs no bytes.
Pixels written by pass 11 get level 3. When layer bit 7 is off every pixel gets level 3.

**Scroll hint.** The compositor remembers the camera and map of the previous frame. If the map is the same and `|dx| <= 40`, `|dy| <= 40`, it reports `scroll_dx = cam_x - old_x` (modulo the map width on wrapping maps) and
`scroll_dy = (cam_y - old_y)/2` cell rows; otherwise 0. `cam_y` is always even (bit 0 ignored).

## 13. `palette_engine`

Turns 64 base colours into the 256 colours the terminal shows. Once per tick (`start`) it recomputes all entries, one DSP datapath, budget 6000 clocks:

1. Colour cycling: for each enabled `CYC`, base colour c inside `first .. first+len-1` reads the entry `first + ((c - first + phase) mod len)`; phase advances every `period` ticks (0 counts as 1; reverse: the other way round). Writing `sel` clears phase and timer; of several matching cycles the lowest number wins; light level and UNLIT are those of c itself.
2. Unlit colours use the base colour as it is. Others: `ch = min(255, (base * mul >> 7) + add)` with the LVL entry of their level.
3. Saturation: `y = (r*77 + g*151 + b*28) >> 8`, `ch = y + (((ch - y) * SAT) >>> 7)`, clamped to 0..255.
4. Theme, with y of step 3, each channel `(y * k) >> 8`: 1: k = (141, 189, 77), then + (16, 28, 12); 2: k = (256, 169, 46); 3: k = (220, 236, 256).
5. Fade and flash: `ch = min(255, (ch * FADE >> 7) + FLASH)`.

The engine keeps two memories of 256 x 24 bits: CUR, the colours just computed, and SENT, the colours the terminal has. Differences of 1 are only sent now and then: nobody sees them, and slow fades would cost many bytes.
A write to the PAL or PALBASE block starts one more pass (after the running one), so that a frame never shows a new map in old colours; so does a `start` that comes during a pass. Cycling phases advance only on `start`. After reset the engine runs one pass on its own.

One pass takes 24 clocks per colour, about 6150. FADE, FLASH and SAT saturate at 255.

Port for `term_engine`: 2 clocks after `pal_addr` come `pal_rgb` = SENT, `pal_dirty` (differs by 2 or more) and `pal_diff` (differs at all). `pal_ack` copies CUR to SENT for the entry that `pal_addr` points to;
the new `pal_rgb` is there 3 clocks later. The colours the terminal shows are therefore always exactly SENT, and constant while a frame is being sent.

## 14. `term_engine`: windows, difference scan, ANSI encoder

Three modules: `term_engine_row` compares one row of cells with what the terminal shows, `term_engine_say` sends fixed texts with numbers filled in (a printf for escape sequences; all of them are listed there),
and `term_engine` decides what to say. The test bench feeds the bytes to a model terminal (`tb/ref/terminal.py`, with the habits of kitty and of xterm) and compares its picture.

**Cell** (18 bits): `{kind[1:0], data[15:0]}`; kind 0 = pixel pair `{top, bottom}` palette indices, 1 = glyph `{code[11:0], style[3:0]}`, 2 = right half of a wide glyph, 3 = unknown.
The shadow memory (8192 x 18, 160 x 50 cells) always describes what the terminal shows now. Cells outside the terminal are unknown and never sent.

**Windows.** Six text windows, higher number on top. Inside a visible window a cell shows TEXT[base + (row-y)*w + (col-x)]. Code 0 is transparent: the pixel cell below shows through (not a lower window).
Code 0xFFF is the right half of a wide glyph. A wide glyph needs its right half next to it, in the same window and on the terminal; a glyph or a half without its partner is shown as a space. Rows 48 and 49 have no pixels; there a transparent cell shows a pixel pair of colour 0 (level 3).
Positions may lie outside the screen (x -512..511, y any); width and height count up to 255. A text space is drawn like a pixel pair of the background colour.

**A frame** (`start`) is bracketed by `ESC[?2026h` and `ESC[?2026l`, so that the terminal shows it all at once; if nothing has to be said, nothing is sent.

1. *Colours.* The engine walks through all 256 entries. One that has to be sent is first acknowledged (`pal_ack`), then read: what is sent is what the palette engine believes to have been sent. All go into one `ESC]4;n;#rrggbb;n;#rrggbb...ESC\`.
   The terminal knows a colour under the number `index ^ 0xC0`, so fully lit colours have the numbers 0..63 and the first 16 the short codes 30..37, 90..97, 40..47, 100..107.
   In direct mode (`SYS_CTRL.DIRECT`, for terminals without OSC 4) changed colours are only marked, cells use `38;2;r;g;b` / `48;2;r;g;b`, and every cell that uses a marked colour is sent again.
2. *Scrolling.* If `scroll_dx`/`scroll_dy` are not zero the terminal moves its own content first, and the shadow's origin moves with it (the 48 view rows are addressed modulo 160 columns and modulo 48 rows, so nothing is copied).
   The background colour is reset before, so that nothing colourful moves into the margins. dx > 0: at the left edge of the view, for each row `ESC[<dx>P ESC[B`. dx < 0: `ESC[<|dx|>@ ESC[B`; if the terminal is wider than the view, per row
   `ESC[row;colH ESC[<n>P ESC[<1+ox>G ESC[<n>@`, which leaves the margins alone. dy: `ESC[<1+oy>;<48+oy>r`, `ESC[<dy>S` (or `T`), `ESC[r`. Columns and rows that come into view are sent in any case.
   `ESC[B` instead of a line feed: it never scrolls and no tty driver rewrites it.
3. *Cells*, row by row: 48 clocks to find the windows of the row, then one column per clock: build the new cell, compare it with the shadow, write it back. Then the cells that differ are encoded.

*Centring.* `ox = (cols-160)/2`, `oy = (rows-50)/2`, 0 if the terminal is smaller.

*Cheapest cell.* Given the current terminal colours (F, B) and a pixel pair (t, b): t==b: a space if B==t; else a full block U+2588 if F==t; else set B=t and send a space. t!=b: F==t and B==b → U+2580 upper half block; F==b and B==t → U+2584 lower half block; otherwise change only the colour that is wrong
(if F==t set B=b; if B==b set F=t; if F==b set B=t and use U+2584; if B==t set F=b and use U+2584; else set both, U+2580). One SGR sequence carries both colours when both change.

*Cursor.* No movement when the cell follows the previous one. To the right in the same row: `ESC[<n>C`. To the cell below the last one: `ESC[B` and a backspace (none if the last cell was the last column of the terminal). Otherwise `ESC[<row>;<col>H`. The number 1 is left out.

*Runs.* If the same character repeats for n more adjacent cells with unchanged colours, `ESC[<n>b` replaces them when that is shorter.

*Glyphs.* Codes 0x20..0x7E are ASCII. Codes ≥ 128 look up `cptable.mem[code-128]` (1024 x 16 bit code points) and are sent as UTF-8. Codes ≥ 256 are two columns wide; the following kind-2 cell is never sent, only recorded. Colours come from TSTYLE; text whose style changes is sent again.

*Healing.* Every 16th frame sends one row and eight colours again, whether they have changed or not, and assumes nothing about the terminal's current colours. After 27 seconds everything has been refreshed, so a byte lost on the way does no lasting harm.
Every 64th frame also sends colours that are off by one.

**Session.** `resync` (new connection, new size, script command): send the init string, then redraw everything. A `redraw` does the same without the init string; so does a change of `SYS_CTRL.DIRECT`. Init string:
`ESC\ ESC[?1049h ESC[r ESC[0m ESC[2J ESC[?25l ESC[?7l ESC[?1003h ESC[?1006h ESC[?1004h ESC[?2048h ESC[=11;1u ESC[?u ESC]2;CLAWD.OS ESC\`: alternate screen, no cursor, no line wrap, mouse, focus and size reports, keyboard with release events. The first `ESC\` ends a sequence that the RESET button may have cut off.
`detach`: `ESC[0m ESC[=0;1u ESC[?2048l ESC[?1004l ESC[?1006l ESC[?1003l ESC[?7h ESC[?25h ESC]104 ESC\ ESC[?1049l`, everything as it was.
`heartbeat`: `ESC[18t ESC[5n` (how large are you, are you there), also while nobody seems to be there. Spaces above are only for reading.
Pending requests are served between frames, inside a long frame at the next row: a heartbeat is slipped in, detach and resync break the frame off.

`busy` is high while a frame is scanned and sent, and until the transmit buffer has fewer than 512 bytes left (`tx_low`): a picture is composed only when it can leave soon, so slow lines get fewer frames, not old ones.

Measured in simulation: full picture 7.4 KB, walking crab about 210 bytes per frame, scrolling by one pixel about 840 bytes, all 256 colours 3 KB; a scan that finds nothing takes 12 000 clocks (0.15 ms).

## 15. `term_input` and `input_ctrl`

**`term_input`** turns the received byte stream into key, mouse and session events.

* Plain bytes: 0x20..0x7E and control codes are key presses without release information. 0x0C (Ctrl-L) requests a resync, 0x11 (Ctrl-Q) and 0x03 (Ctrl-C) request detach. 0x7F and 0x08 are backspace. A lone ESC (no byte within 50 ms) is the escape key.
* `CSI A/B/C/D`, `SS3 A/B/C/D`: arrows. `CSI 1;m:e A..D` with event type e (1 press, 2 repeat, 3 release).
* `CSI code[:alt...];m:e[;text] u`: kitty keyboard protocol, code is a Unicode number (27 escape, 13 enter, 9 tab, 127 backspace). Modifier-only and unknown codes ≥ 128 are ignored. Ctrl-L and Ctrl-Q arrive as code 108/113 with modifier bit 2 (value-1).
  Receiving an event field sets `kbd_ext`.
* `CSI < b;x;y M/m`: mouse. b[1:0] button, b[5] motion, b[6] wheel (b[0]: down). Coordinates become view pixels: `x-1-ox`, `(y-1-oy)*2`, clamped to 0..159 / 0..95.
* `CSI 8;rows;cols t`: size reply. `CSI 0 n`, `CSI r;c R`, `CSI ? ... c/u/y`: replies, only prove presence.
* `CSI ? flags u` answers the question in the init string: with flags bit 1 the terminal reports key releases, and `kbd_ext` is set. An event field sets it as well. `CSI 48;rows;cols;..t` is a size report on resizing.
* `CSI O` (the window lost the focus) releases all keys.
* Key events: `key.down`, `key.rep`, `key.up`. `down` and `up` together mean a press whose release will not be reported. Keys with Ctrl, Alt or Super are not game keys, but their releases count.
* Session: any received sequence is a sign of life. The first one makes the engine ask for the size; `present` rises and `connect` pulses with the answer or after 150 ms. The key that woke it up is swallowed. 5 s of silence → `present` drops.
  A changed size pulses `connect`. `heartbeat` pulses once per second, also while nobody is there, so that a terminal that is opened later is noticed without a key press.
  Ctrl-Q and Ctrl-C pulse `detach`; then there are no heartbeats and only a key press (not a reply) brings the picture back. Ctrl-L redraws everything.
* A malformed sequence is dropped; the parser must always recover at the next ESC or after 100 ms.

**`input_ctrl`** debounces the buttons (5 ms), detects long presses (0.8 s), double presses (0.3 s) and combinations, debounces switches, and owns the INP block.

* Pad: key press sets the bit; the release clears it, or, if none will come, it clears `KEYHOLD` ticks (1..63) after the last press or repeat. Buttons OR into the pad through BTNMAP.
  Keys: arrows and WASD → direction; space, enter, z, j → A; x, k, escape, backspace → B; tab, m, i → MENU; c, l, e → X. Letters work in either case.
* PADP, PADR, switch-changed and mouse-moved flags collect edges and are presented for exactly one tick (latched at `tick`).
* Events go to a 16-entry FIFO, read by INP_EVT. Reading has a side effect: the pop happens once per bus read. When full, new events are dropped.
  A key press (not a repeat) always produces EV_KEY as well, with lower-case ASCII; arrows give codes 0x101 up, 0x102 down, 0x103 right, 0x104 left.
  A short press is reported on release, unless it was part of a long, double or combo event.

## 16. `led_engine`

Four RGB channels and four mono LEDs with patterns computed in hardware (`RP_*`, `MP_*`), so the board stays alive with no script running. Each RGB channel: colours A and B in RGB565, speed (phase increment per 1/30 s tick, 8.8 phase wheel; 16 ≈ half a cycle per second),
brightness and phase offset. Colour interpolation, then brightness, then gamma (square), then 10-bit PWM at 4 kHz or more. The final duty cycle is limited by `LED_MASTER`; the reset value 64 keeps every channel below 25 %. Outputs are active high.
Patterns advance on `tick`, interpolated between ticks if that is cheap. RP_FIRE, RP_STORM and RP_SPARK use random numbers.

## 17. `flash_ctrl`

SPI flash engine for save games. It can only touch the save region, the last 512 KB of the 16 MB flash (0xF80000..0xFFFFFF); the bitstream (at most 2.2 MB from address 0) is out of reach by construction: the upper address bits are constants.

* FCMD 1 reads 256 bytes of page FPAGE into FBUF, 3 programs a page from FBUF, 2 erases the 64 KB sector that contains FPAGE, 4 reads the JEDEC id. Words are stored low byte first.
* Erase and program need the arm sequence (0xC1A0, then 0x5AFE to FARM, nothing else written in between); each arming allows one command. Without it the command is refused (FSTAT.b1).
* SPI mode 0, clock = clk/8 (10 MHz), single-bit commands 0x9F, 0x03, 0x06, 0x02, 0xD8, 0x05. Erase and program poll the status register until WIP clears (timeout 5 s → error, reported as FSTAT.b1).
  After reset, before the first command, send 16 clock pulses with `spi_cs_n` high: STARTUPE2 swallows the first ones after configuration.
  Then poll the status register until the flash is ready: RESET may have come in the middle of an erase or a program, and the flash goes on with it.
* Pins: `spi_cs_n`, `spi_sck`, `spi_mosi`, `spi_miso`. The top level sends `spi_sck` through STARTUPE2 and holds DQ2/DQ3 high.

## 18. `uart_phy`

8N1 receiver and transmitter with a fractional baud generator (phase accumulator), a 1024-byte TX FIFO and automatic rate detection. Received bytes are handed over as they come; `term_input` keeps up with 3 Mbaud.

* Rates: 115200, 230400, 460800, 921600, 1 M, 1.5 M, 2 M, 3 M. Power-up rate: `BAUD_DEF` (2 M).
* Detection: the receiver becomes *unlocked* after a framing error, a low pulse shorter than 0.7 bit times, three pulses in a row that are 0.7 to 1.7 bits but not one bit long (±12 %), or four characters in a row that are 0 or have bit 7 set and contain no pulse of one bit
  (a sender at about half the rate, whose carriage return looks like two correct characters). It waits until the line has been high for 100 µs, measures the next low pulse (the start bit of a character whose bit 0 is 1, such as `U`, carriage return or `1`)
  and locks to the nearest rate within 12 %; if none is that close it stays unlocked. The measured character is consumed. So the user presses Return two or three times after changing the rate. A break longer than 100 µs is ignored. Transmission continues at the old rate until the new lock.
* Flow control: XOFF (0x13) pauses transmission after the current byte, for at most 100 ms; any other received byte resumes it at once. XOFF is not passed on. (XON shares its code with Ctrl-Q, so it is passed on only when no XOFF is in force.)
* `BAUD` register value: locked rate / 100. `tx_low`: fewer than 512 bytes wait in the transmit FIFO.

## 19. Block RAM budget (RAMB36, 50 available)

| Memory | Size | RAMB36 |
|---|---|---|
| Code + constants | 20K x 18 | 10 |
| Data RAM | 4K x 16 | 2 |
| Thread-local words | 2K x 16 | 1 |
| World tiles | 12K x 16 | 6 |
| Graphics, and 2K words of constants in the spare bits | 14K x 36 | 14 |
| Back buffer | 2 x 8K x 8 | 4 |
| Shadow | 8K x 18 | 4 |
| Particles | 512 x 60 | 1 |
| CA grid | 4 x 4K x 4 | 2 |
| Creatures | 512 x 72 | 1 |
| Vegetation | 1K x 16 | 0.5 |
| Entities | 1K x 16 | 0.5 |
| Text cells | 2K x 16 | 1 |
| Flow fields, two buffers | 4K x 9 | 1 |
| Hills, other small tables | | 0.5 |
| **Total** | | **48.5** |

The two large constant memories (code, graphics) are written as RAMs with a write enable that never comes: Vivado documents one block RAM for one write port and two read ports, but not for a ROM with two read ports.

The code point table (1K x 16) and the transmit FIFO (1K x 8) are LUT RAM, together about 450 of the 2,500 LUTs that are used as memory.

Everything else must fit LUT RAM. A module that needs more block RAM than listed here must say so in its report.

## 20. Integration: `clawd_core` and `clawd_top`

* `clawd_core` contains everything except clock generation, UART serialisation, time pulses and board primitives. It talks to the terminal through byte streams, so
  a simulation can run it as fast as it goes. Inputs `tick` (30 Hz) and `ms` (1 kHz) come from outside; output `settled` tells a simulator that the world has finished its tick, `idle` that the frame has been sent as well.
* `clawd_top` adds the MMCM, reset synchroniser, `tick`/`ms` generator, `uart_phy`, `STARTUPE2` and the pins.
* `rng32` (xorshift, a new word every clock) is shared by all engines. Modules that need several independent random fields in one clock must use different bit positions,
  and must not derive a position and a decision from the same bits.
* Memory images are found through the macro `MEM_PATH` (`sim/inc/mem_path.svh` for simulation, written by `vivado/build.tcl` for synthesis).

Entity RAM port B belongs to `entity_engine` while it is busy and to the compositor otherwise.
