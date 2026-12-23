# Playing CLAWD.OS without a board

`sim/clawd_sim.cpp` runs the real RTL (`clawd_core`, compiled by Verilator) and plays the role of everything around it: time, buttons, the SPI flash and the terminal.
It is the tool with which scripts, art and engines are tested together. Nothing in it implements game logic.

```
sim/run.sh scenario.txt               build if RTL, art or scripts changed, then run
sim/run.sh -c "connect; ticks 60; shot build/shots/a.png"      commands from the command line, separated by ;
sim/run.sh --fast ...                 link without waveforms and checks for speed (default)   --trace FILE.fst   record waves
```

The exit code is 0 only if every command succeeded and the core reported no error. Relative file names are relative to the project root. Lines starting with `#` are comments.

| Command | Effect |
|---|---|
| `connect [COLS ROWS] [plain]` | a terminal appears; it answers `ESC[18t`, `ESC[5n`; without `plain` it reports key releases (kitty protocol). Default 160 50 |
| `disconnect` | the terminal stops answering and reading |
| `resize COLS ROWS` | the terminal changes size |
| `ticks N` | run N world ticks (30 per second of game time); every frame is received and decoded |
| `fast N` | run N ticks while the terminal does not read: the world runs on, frames stall. About ten times faster |
| `baud N` | limit the byte stream to N baud (0 = unlimited, default); makes frame rates realistic |
| `key NAME [N]`, `down NAME`, `up NAME` | press and release (held N ticks, default 2); NAME: `left right up down enter space esc tab backspace` or a character |
| `type "text"` | one key per 2 ticks |
| `btn I [N]`, `btndown I`, `btnup I`, `sw I 0/1` | board buttons and switches |
| `mouse X Y [down/up/move/wheelup/wheeldown]` | position in view pixels |
| `shot FILE.png [SCALE]` | picture of the terminal as decoded from the byte stream, text included |
| `gif FILE.gif N STEP [SCALE]` | run N ticks, record every STEP-th tick |
| `text` | print all text on the screen; `cells X Y W H` prints the decoded cells of an area |
| `expect "text"` | fail unless the text is on the screen; `wait_text "text" N` waits up to N ticks |
| `peek NAME`, `poke NAME VALUE` | script variable by name (`coins`, `plot[3].wet`), hardware register (`ENT[0].x`, `VID_CAMX`) or hex address |
| `assert NAME OP VALUE` | OP: `== != < <= > >=` (signed) |
| `check` | compare the decoded terminal cell by cell with the FPGA's back buffer, palette and text windows; fail on any difference |
| `stats` | ticks, frames, bytes per frame, changed cells, clocks per engine since the last `stats` |
| `threads` | state, program position (function name) and stack depth of all 32 threads |
| `dbg on/off` | print `dbg()` output of scripts with thread and tick |
| `flash load/save FILE` | contents of the save region |
| `reset` | press RESET; `powercycle` also forgets RAM contents |
| `echo "text"` | print |

**Speed.** The next tick starts as soon as the machine reports that it is idle, so the simulation runs faster than real time.

**Terminal model.** A strict decoder: it knows exactly the sequences that HARDWARE.md section 14 lists and reports every other byte sequence as an error, together with its position. It checks that the terminal
is never written outside its size, that every frame is wrapped in the synchronised-update pair, and that `detach` restores the modes.

**Flash model.** 16 MB, commands 0x9F 0x03 0x06 0x02 0xD8 0x05, program only clears bits, erase takes simulated time, writes without write-enable are ignored and reported, any erase or program outside the save region is an error.
