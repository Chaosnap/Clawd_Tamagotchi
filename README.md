# CLAWD.OS

> An entire living pixel world, synthesized into silicon.
> 一整个活着的像素世界，综合进一块硅片。

A retro pixel life game that runs entirely inside an FPGA: a **Digilent Arty A7-35T** simulates the world, draws it and sends the finished picture as
24-bit ANSI pixel art over its USB UART. The computer on the other end is only a terminal and a keyboard; no processor board, no display, no network.

**Status: work in progress.** This README will be replaced by a complete one when the game is finished.

| Part | State |
|---|---|
| Architecture, register map, instruction set, language, art specifications (`docs/`) | done |
| RTL: 32-thread processor, entities, particles, artificial life, cellular automaton, flow fields, palette, compositor, terminal renderer, UART, flash, LEDs, inputs (`rtl/`) | done, every module passes its own testbench in simulation |
| Compiler for the script language *Pinch*, instruction-set simulator, art tools (`tools/`) | done |
| Pixel art: 小克 with clothes, hats and tools, neighbours, maps, mini-game tiles (`assets/`) | done |
| Game scripts: life at home, garden, forest (`game/`) | in progress; neighbours, shop, menus, save screen and mini games are still missing |
| Vivado scripts and constraints (`vivado/`, `constraints/`) | written, **never run**: no synthesis, timing or resource numbers yet |
| Real board and real terminal | **not tested yet** |

## Where to look

* [`docs/ARCHITECTURE.zh.md`](docs/ARCHITECTURE.zh.md): feasibility, comparison of architectures, budget, plan (Chinese)
* [`docs/GAME_DESIGN.md`](docs/GAME_DESIGN.md): the world and its rules
* [`docs/spec/HARDWARE.md`](docs/spec/HARDWARE.md): exact behaviour of every module; [`REGISTERS.md`](docs/spec/REGISTERS.md), [`PINCH.md`](docs/spec/PINCH.md), [`ASSETS.md`](docs/spec/ASSETS.md), [`SIMULATION.md`](docs/spec/SIMULATION.md)

```
sim/lint.sh                                   # Verilator and Icarus on every module
tb/run.sh                                     # self-checking testbenches (Verilator)
sim/run.sh -c "connect; ticks 60; shot build/shots/a"   # play the real RTL without a board, picture in build/shots/a.png
```

## Credits

Clawd is a character of Anthropic; this is an unofficial, non-commercial fan project. The hero's poses, expressions and costumes are adapted from
[Clawd on Desk](https://github.com/rullerzhou-afk/clawd-on-desk) by 鹿鹿 ([@rullerzhou-afk](https://github.com/rullerzhou-afk)) with the artist's written permission and were redrawn for this game.
All rights in the originals stay with their holders and they may not be used commercially. Details: [`NOTICE.md`](NOTICE.md).
