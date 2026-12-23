# CLAWD.OS

> An entire living pixel world, synthesized into silicon.

**[中文说明](README.zh.md)** · [Guide to the board](docs/GUIDE.zh.md) · [Architecture](docs/ARCHITECTURE.zh.md) · [Performance](docs/PERFORMANCE.zh.md) · [Game design](docs/GAME_DESIGN.md)

<p align="center"><img src="docs/img/clawd_os.gif" width="800" alt="The title picture, Clawd writing code, walking through his garden and a night storm, two of the mini games"></p>

CLAWD.OS is a retro life game that runs entirely inside an FPGA. A **Digilent Arty A7-35T** simulates the world, draws it and sends the finished picture as
24-bit ANSI pixel art through its USB cable. No processor board, no display, no network, nothing to plug in: the computer at the other end is only a terminal and a keyboard.

小克, a small orange crab, lives in a house between a garden and the sea. He writes code, burns pancakes, fishes, solders gadgets of doubtful use and slowly finds out that his whole world runs inside a chip.
You can steer him, or leave the board on your desk and let him live. **The world never stops**: close the terminal and it goes on, and the eight lamps of the board tell you how he is.

| | | |
|---|---|---|
| <img src="docs/img/studio_en.png" alt="Studio"> | <img src="docs/img/kitchen_en.png" alt="Kitchen"> | <img src="docs/img/garden_en.png" alt="Garden"> |
| Shipping things at night, with help from the cat | Pancakes, if he stops the marker in the gold | Twelve plots, a pond, bees, and butterflies that evolve |
| <img src="docs/img/storm_en.png" alt="Storm"> | <img src="docs/img/river_en.png" alt="River"> | <img src="docs/img/winter_en.png" alt="Winter"> |
| Weather that has travelled here from the beach | Real fish, and sometimes something larger | Four days of winter |
| <img src="docs/img/shop_en.png" alt="Shop"> | <img src="docs/img/magic_en.png" alt="Magic"> | <img src="docs/img/die_en.png" alt="The Die"> |
| 37 outfits, sold by a hermit crab in a teapot | Nine spells | The hidden place behind the round door |
| <img src="docs/img/runner_en.png" alt="Crab Runner"> | <img src="docs/img/circuit_en.png" alt="Circuit Puzzle"> | <img src="docs/img/tank_en.png" alt="Particle Sandbox"> |
| Crab Runner | Circuit Puzzle | Particle Sandbox, 15,360 cells of falling sand |
| <img src="docs/img/bugs_en.png" alt="Bug Hunt"> | <img src="docs/img/mine_en.png" alt="Silicon Miner"> | <img src="docs/img/talk_en.png" alt="Otto"> |
| Bug Hunt | Silicon Miner, another cave for every day and level | Otto, who knows about fishing |

<sub>Every picture is decoded from the bytes that the simulated chip sends to the terminal (`sim/gallery.py`).</sub>

## Play

You need the board, its USB cable, [openFPGALoader](https://github.com/trabucayre/openFPGALoader), Python 3 and a terminal with true colour; the game is made for [kitty](https://sw.kovidgoyal.net/kitty/).

```bash
openFPGALoader -b arty_a7_35t release/clawd_os_en.bit      # into the FPGA only, gone after power-off
python3 tools/play.py --window                             # finds the port, opens a window of the right size
```

Arrows walk, space does what the lower right corner says, Tab opens the menu, C casts spells, Ctrl-Q leaves. After 40 seconds without a key he lives on by himself.
Starting without a computer, writing the flash, backups and trouble shooting: [guide](docs/GUIDE.zh.md) (Chinese).
Both bitstreams are in [`release/`](release) and on the [releases page](https://github.com/Chaosnap/Clawd_Tamagotchi/releases).

For a film of it, `python3 tools/present.py --window` walks him through the world and plays the mini games by itself while you record the screen. It only presses keys and writes the two lines below the picture, everything else comes from the board.

## What is in there

* **Eleven neighbours**, each on a hardware thread of its own: a snail that needs half a day to cross the garden, a sparrow with the post, an owl with riddles, a cleaning robot that gets stuck, a cat that sleeps where it is warm.
* **Evolution**: every fish, bee and firefly carries twelve bits of genes for colour, speed, senses, thrift, bedtime and size. Butterflies, beetles and the big fish eat, breed, mutate, starve and grow old. After a day or two in the world their colours have changed; keep catching the biggest fish, and only small ones are left ([try it](sim/evolve.py)).
* **Weather as a simulation**: 32 cells of air drift around the world, drink at the sea and rain out over the hills. The sign in the garden can give an honest forecast.
* **Six mini games** on the same engines: Crab Runner, Bug Hunt, Fishing, Silicon Miner, Circuit Puzzle, Particle Sandbox. And Crab Says, for the board alone.
* **Things to get**: 40 items, 37 outfits, nine spells, four gadgets, eight pieces of furniture, five skills, friends, and a mystery with an ending.
* **Saved games** in the board's own flash: three places and one for the nights, safe against power cuts. The hardware can only reach the last 512 KB of the chip.

## The board is part of the world

| | He lives on his own | You steer (SW0 on, or a key was pressed) |
|---|---|---|
| BTN3 · BTN2 · BTN1 · BTN0 | call him · lamp · feed him · stroke him | left · right · back · do |
| two middle ones | *Crab Says*: repeat the row of lamps | leave a mini game |
| two outer ones for three seconds | save | save |

SW1 makes time run eight times as fast, SW2 switches to green pocket-game colours, SW3 turns the coloured lamps into a night light.
LD4 is his heartbeat, LD5 hunger, LD6 tiredness, LD7 news. The four RGB lamps show sky, mood, what he is doing, and the weather.

## How it works

```
 keyboard, mouse ─▶ term_input ──┐                                 ┌─▶ terminal
 buttons, switches ▶ input_ctrl ─┤                                 │
                                 ▼                                 │
 30 Hz ─▶ sys_ctrl ─▶ entity_engine ─▶ claw_core ─▶ compositor ─▶ term_engine ─▶ uart_phy, 2 Mbaud
              │         64 sprites,     32 hardware   11 layers,     windows, changes only,
              │         physics         threads       light          ANSI encoder
              └─▶ particle_engine │ life_engine │ ca_engine │ palette_engine │ path_engine       (all at the same time)
                  512 particles     384 creatures  160 x 96     256 colours      flow fields
```

* **Whatever is repeated thousands of times is an engine; whatever is decided once is a script.** Seven engines are dedicated logic, five of them work at the same time as the scripts. Decisions run on `claw_core`, a barrel processor made for this game: 32 threads take turns every clock, so no neighbour ever waits for another.
* **A language and a compiler for it.** 3,400 lines of *Pinch*, a small C-like language, are compiled by a Python program without dependencies into 18-bit instructions, which fill the width of a block RAM exactly.
* **Light is a palette.** Dusk, lightning and glittering water only change the colour table of the terminal; no pixel is sent again.
* **Only changes travel.** The chip remembers what the terminal shows, lets it scroll its own content and picks the cheapest way to write each cell. A full picture takes 7.4 KB, a step of the crab about 200 bytes. Every frame is shown at once, nothing flickers.
* **No bit is wasted.** The picture memory is 36 bits wide and needs 32; the other four hold constants of the scripts.

## Numbers

Vivado 2025.2, after routing, for the xc7a35ticsg324-1L. More in the [performance report](docs/PERFORMANCE.zh.md).

| | |
|---|---|
| Logic | 15,712 of 20,800 LUTs (76 %), 11,387 flip-flops (27 %), 15 of 90 DSPs |
| Block RAM | 48.5 of 50 (97 %): art 14, scripts 13, picture buffers 8, maps 6, the rest in the engines |
| Clock | 80 MHz with 1.24 ns to spare; the same code still closes at 110 MHz |
| Power | 0.39 W (estimate) |
| Simulated 30 times a second | up to 64 bodies with physics, 512 particles, 384 creatures, 15,360 cells, 32 threads |
| Load | the busiest tick takes 11 % of its time: the chip could run this world nine times as fast |
| Limits of this chip | 1,024 particles or 1,024 creatures instead, by changing one parameter |
| Serial line | 2 Mbaud; 20 to 30 pictures a second while something moves |

## Build it yourself

```bash
python3 tools/build_assets.py && python3 tools/pinch.py game/main.pin --lang en     # pictures and scripts → mem/
sim/lint.sh && tb/run.sh                                                            # lint, self-checking testbenches (Verilator)
sim/run.sh -c "connect; ticks 90; key right 20; shot build/shots/a.png"             # play the real RTL without a board
python3 sim/bots.py --lang en                                                       # players for every game, every door and place, the story and the menus
vivado -mode batch -source vivado/build.tcl -tclargs tag=mine                       # bitstream and reports → vivado/out/mine
```

Clock, number of particles and creatures and the size of the memories are options of [`vivado/build.tcl`](vivado/build.tcl).

## What has been tested, and what has not

* Every module has a self-checking testbench; most compare each value with a reference model in Python. The compiler is tested against an instruction-set simulator, and that against the RTL.
* Bots play all mini games, the story up to its ending, the menus and the saved games on the simulated chip. The simulator decodes the byte stream like a terminal and compares every cell with the chip's own picture.
* Known: with time running eight times as fast (SW1) and nobody there for long, he can run out of food. It makes him unhappy, nothing worse.
* **All of this happens in simulation.** A real board and a real terminal have not been tested systematically yet. If something behaves differently there, please open an issue.

## Where things are

| | |
|---|---|
| [`rtl/`](rtl) | SystemVerilog: processor, engines, video, terminal, inputs, flash, board |
| [`game/`](game) | the scripts; [who owns what](docs/spec/SCRIPTS.md), [language](docs/spec/PINCH.md) |
| [`assets/`](assets) | all pictures and maps, drawn in Python |
| [`tools/`](tools) | compiler, instruction-set simulator, art and register generators, `play.py` |
| [`tb/`](tb), [`sim/`](sim) | testbenches, reference models; the whole chip in simulation ([how](docs/spec/SIMULATION.md)) |
| [`vivado/`](vivado), [`constraints/`](constraints) | build, load and flash scripts, pins |
| [`docs/`](docs) | architecture, performance, guide; [exact behaviour of the hardware](docs/spec/HARDWARE.md), [registers](docs/spec/REGISTERS.md) |

## Credits

Clawd is a character of Anthropic. This is an unofficial, non-commercial fan project, not affiliated with or endorsed by Anthropic.

Poses, expressions and costumes of the hero are inspired by [Clawd on Desk](https://github.com/rullerzhou-afk/clawd-on-desk) by **鹿鹿 ([@rullerzhou-afk](https://github.com/rullerzhou-afk))**. All rights in the originals stay with their holders; they may not be used commercially. Everything else was made for this game. Details: [`NOTICE.md`](NOTICE.md).
