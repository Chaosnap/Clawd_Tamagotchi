# Playing CLAWD.OS without a board

`sim/clawd_sim.cpp` runs the real RTL, compiled by Verilator, and plays the role of everything around it: time, buttons, the SPI flash and the terminal.
It is the tool with which scripts, art and engines are tested together. Nothing in it knows the rules of the game.

| Script | What it does |
|---|---|
| `sim/run.sh [--lang zh\|en] [--game FILE.pin] A.txt B.txt …` | compiles the game, builds the simulator if the RTL has changed, plays the scenarios side by side, each on a chip of its own |
| `sim/run.sh -c "connect; ticks 60; shot build/shots/a.png" [-c "…"]` | the same with commands from the command line, separated by `;`. `sim/run.sh -` reads them from stdin. `--trace FILE.fst` records waves |
| `python3 sim/bots.py [--lang zh\|en] [NAME …]` | players for all mini games, Crab Says, the story events and the ending: they see what a person sees, press keys and have to reach a goal. `fishing_slow` looks at the line only every 8 ticks, about as quick as a person. Besides: every door on foot (`tour_*`), every place with the space key (`hand_*`), somebody who goes away in the middle of it (`leave_*`: no page, bar or game may wait for ever), every activity on his own (`alone_*`), a first day from power-on with nothing but keys (`first_day_*`), days without anybody (`life_*`; with `LIMIT=1200` they last three times as long as usual and do not pass at present: the walk from his room to the river takes longer than the 1500 ticks they allow, and at eight times the speed his food runs out) |
| `python3 sim/measure.py [--lang zh\|en]` | clocks per tick, bytes per picture and pictures per second of typical scenes, as a table |
| `python3 sim/evolve.py [days] [seed]` | what evolution does to the big fish, butterflies and beetles, with and without somebody who takes the biggest fish (reference model, a few seconds a day) |
| `python3 sim/gallery.py [--lang zh\|en] [NAME …]` | the pictures and the film of the README, in `build/img`; needs Pillow |
| `python3 sim/show.py [--tag NAME] [SCENE …]` | `tools/present.py` on the simulated chip: the same script and the same bytes, keys arrive a tick late. A second, strict decoder looks at the window and leaves pictures `build/shots/show_NAME_*.png`. `--replay build/present.rec` walks through a record of the real board. `--at PLACE X` puts him there first, `--day N` chooses the day (another cave, other weather) |
| `sim/board.sh -c "…"` | plays on the whole board (`clawd_top`) through its pins: 2 Mbaud serial line, flash clock, all 2.7 million clocks of a tick |
| `sim/board.sh --netlist vivado/out/TAG/netlist.v -c "…"` | the same on the circuit that Vivado made as well (`vivado/remote.sh tag=TAG netlist=1`); every pin of both has to agree at every clock |
| `sim/remote.sh [-g FOLDER --] COMMAND` | copies the project to a simulation host, runs the command there, brings a result folder back. The host is set in `.remote.env`, see the header |
| `sim/lint.sh`, `tb/run.sh` | lint with Verilator and Icarus; self-checking testbenches of the modules |
| `python3 tb/pinch_test.py`, `tb/circuit_test.py [N]`, `tb/play_test.py` | tests that need only Python: the compiler against the instruction-set simulator; N random boards of every level of the Circuit Puzzle, each solved and lit by the game's own code; `play.py` between a model of the board and terminals of different speed |

The exit code is 0 only if every command succeeded and the chip reported no error. File names are relative to the project root. Lines starting with `#` are comments.

| Command | Effect |
|---|---|
| `connect [COLS ROWS] [plain]` | a terminal appears; it answers `ESC[18t`, `ESC[5n`; without `plain` it reports key releases (kitty protocol). Default 160 50 |
| `disconnect` | the terminal stops answering and reading |
| `resize COLS ROWS` | the terminal changes size |
| `ticks N` | run N world ticks (30 per second of game time) |
| `line N [HEX]` | somebody else is the terminal from now on: sends these bytes to the chip, runs N ticks and prints the bytes that the chip has sent (`sim/show.py` plays `tools/present.py` this way) |
| `every N` | the terminal takes only every N-th frame: the world runs on, pictures cost no time. `shot`, `text`, `expect` and `check` bring the picture up to date first |
| `minutes N` | N minutes pass on the millisecond clock (uptime, time-outs) without a tick of the world |
| `fast N` | run N ticks while the terminal does not read; `show N` run N ticks with every frame |
| `baud N` | limit the byte stream to N baud (0 = unlimited, default); makes frame rates realistic |
| `key NAME [N]`, `down NAME`, `up NAME` | press and release (held N ticks, default 2); NAME: `left right up down enter space esc tab backspace ctrl-c` or a character |
| `type "text"` | one key per 2 ticks |
| `btn I [N]`, `btndown I`, `btnup I`, `sw I 0/1` | board buttons and switches |
| `mouse X Y [down/up/move/wheelup/wheeldown]` | position in view pixels |
| `shot FILE.png [SCALE]` | picture of the terminal as decoded from the byte stream, text included |
| `gif FILE.gif N STEP [SCALE]` | run N ticks, record every STEP-th tick |
| `text` | print all text on the screen |
| `expect "text"` | fail unless the text is on the screen; `wait_text "text" N` waits up to N ticks |
| `peek NAME …`, `poke NAME VALUE`, `dump NAME N` | script variable by name (`coins`, `plot[3].wet`), hardware register (`ENT[0].x`, `VID_CAMX`) or hex address |
| `assert NAME OP VALUE` | OP: `== != < <= > >=` (signed); `until NAME OP VALUE N` waits up to N ticks for it |
| `check` | compare the decoded terminal cell by cell with the chip's back buffer, palette and text windows; fail on any difference |
| `stats` | ticks, frames, bytes per frame, clocks per engine since the last `stats` |
| `threads` | state, program position (function name) and stack depth of all 32 threads |
| `dbg on/off` | print `dbg()` output of scripts with thread and tick |
| `flash load/save FILE` | contents of the save region |
| `reset` | press RESET |
| `echo "text"`, `quit` | |
| `clocks N`, `pins FILE` | only `sim/board.sh`: run N clocks; record every change of a pin with its clock |

`sim/board.sh` sees only pins: there `peek`, `poke`, `assert`, `check` and `threads` do not exist.

**Speed.** With `sim/run.sh` the next tick starts as soon as the machine reports that it is idle: about 8 ticks per second on one processor core. The whole board runs at 0.3 ticks per second, its netlist at about a hundredth of that.

**Terminal model.** A strict decoder: it knows exactly the sequences that HARDWARE.md section 14 lists and reports every other byte sequence as an error, together with its position. It checks that the terminal
is never written outside its size, that every frame is wrapped in the synchronised-update pair, and that `detach` restores the modes.

**Flash model.** 16 MB, commands 0x9F 0x03 0x06 0x02 0xD8 0x05, program only clears bits, erase takes simulated time, writes without write-enable are ignored and reported, any erase or program outside the save region is an error.

**Models of the Xilinx cells** (`sim/models/xilinx_cells.v`) describe what the cells do at a clock edge, without delays, and stop the simulation at a setting they do not know. A block RAM read that the real chip does not define
(the other port writes the same word and is not in READ_FIRST mode) returns wrong data on purpose and prints a message, so that a design which relies on it fails the comparison.
