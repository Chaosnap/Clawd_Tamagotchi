# Pinch, the CLAWD.OS script language

Pinch is a small C-like language for `claw_core`. The compiler is `tools/pinch.py` (Python standard library only).
Every value is a 16-bit word. Files end in `.pin`, UTF-8.

```
python3 tools/pinch.py game/main.pin --lang en          # or --lang zh
```
writes `mem/code_b0.mem` .. (18-bit words, 4096 per file), `mem/data.mem`, `mem/cptable.mem`,
`build/game.lst` (listing with source lines) and `build/game.sym.json`, and prints how much code, string space, data RAM,
thread-local space and stack the program needs. Anything over a limit is an error that names the function.

## Declarations

```c
include "lib/ui.pin";              // each file is included once; path relative to game/

const SPEED = 3 * 32;              // compile-time expression
enum { ROOM, STUDIO, KITCHEN };    // 0, 1, 2; "NAME = value" is allowed
var score;                         // global in data RAM, 0 at reset
var grid[64];                      // array
var lives = 3, best = 100;         // initial values
persist var coins = 50;            // lives in the first 512 words, the save image
persist record plot[12] { crop, stage, wet, timer }
record npc[16] { map, mood, state, home }           // array of structs in data RAM
table PRICE = { 5, 12, 40 };       // constants; the compiler decides where they lie
table NAMES = { "Moss", "Pagu" };  // string addresses
table ACTS  = { act_read, act_cook };   // function addresses
io SYS_TICK @ 0x1400;              // single memory-mapped register
mem WORLD @ 0x4000 [16384];        // memory-mapped array
record ENT @ 0x1000 [64] stride 16 { x, y, vx }     // memory-mapped structs
inline px(n) = n << 5;             // expression macro with parameters, no call overhead
```

`game/gen/regs.pin` (all hardware registers) and `game/gen/assets.pin` (animations, tiles, maps, spots) are generated.

## Functions and threads

```c
func add(a, b) { return a + b; }           // "func" may not be nested; a function without return gives 0
func npc_moss(me) {                        // thread entry: at most one parameter
  while (1) {
    if (player_near(me)) greet(me);
    wait(rndn(60) + 30);                   // sleeps this hardware thread only
  }
}
func main() { spawn(8, npc_moss, 3); }     // thread 0 starts in main()
```

* Locals are declared with `var` anywhere in a block (scope: to the end of the block). Scalars only.
* **No recursion.** Locals and parameters get fixed thread-local addresses, overlaid along the call graph; every thread has its own copy, so many
  threads can run the same function at once. The compiler rejects recursion and more than 64 live words per thread.
* `&f` or a function name in a table is a function address; `call(fp)` and `call(fp, x)` call it. All functions called through the same table must take the
  same number of parameters, 0 or 1. The compiler has to know who can be called: functions that stand in a table are called as `call(TABLE[i])`, directly; a call through a variable
  reaches the functions whose names are used as values inside other functions (`pick(title, n, food_line, 0)`) and that have the same number of parameters.
* A thread that returns from its entry function halts.
* Unused functions, tables and strings are not placed in memory. Instructions and constants share the code memory; how constants are spread over
  the memories is described under "Strings". Conditional jumps reach only the 16K words in which they stand, so no function is laid across the border at 16 384.
* Pieces of code that occur several times become shared pieces (`_0`, `_1` .. in the listing). They may nest three deep on top of the program's own calls. `--quick` switches this off.

## Statements

`if / else`, `while`, `do … while`, `for (init; cond; step)`, `break`, `continue`, `return`, blocks, expression statements,
assignment `= += -= *= /= %= &= |= ^= <<= >>=`, `++` and `--` as statements.

```c
switch (state) {               // no fall-through; "break" inside a case leaves the enclosing LOOP
  case IDLE, REST: rest();
  case WALK: { step(); step(); }
  default: panic();
}
```

## Expressions

C precedence. `>>` is arithmetic, `>>>` logical. Comparisons are signed. `&&` and `||` short-circuit and give 0 or 1. `?:` works.
`/` and `%` are **unsigned**; use `sdiv(a, b)` from the library for negative numbers.
Numbers: decimal, `0x1F`, `0b101`, `'c'` (glyph code of a character). Constant expressions are folded with 16-bit wrap-around.

Array and record access: `grid[i]`, `plot[i].wet`, `ENT[e].vx += 4`. `ENT[..]` fields compile to the short `LDE`/`STE` instructions.
`len(T)` gives the number of elements of an array, record or table; `addr(x)` the address of a global; `lang()` is 0 for English, 1 for Chinese.

Built-in functions, one instruction each unless noted:

| Call | Meaning |
|---|---|
| `wait(n)` | sleep n ticks (at least 1) |
| `halt()`, `tid()`, `now()` | stop this thread; own thread number; tick counter |
| `spawn(t, f, arg)`, `kill(t)`, `alive(t)` | thread control; arg is 0..2047 |
| `rnd()`, `rndn(n)` | random word; random number below n |
| `hash(x, y)`, `noise(x, y)` | repeatable 16-bit hash; smooth noise 0..255 with 4 fraction bits per axis |
| `sin8(p)`, `cos8(p)` | -127..127, full circle = 256 |
| `min max abs sgn neg` | signed |
| `mulq8(a, b)`, `mulh(a, b)` | signed product >> 8, >> 16 |
| `ltu(a, b)`, `geu(a, b)` | unsigned comparison |
| `sxt8(a)`, `swapb(a)`, `lo(a)`, `hi(a)` | bytes |
| `peek(a)`, `poke(a, v)`, `ldc(a)` | data space by address; constant (a table, a table entry or a string) by address |
| `dbg(v)` | prints in simulation |
| `reboot()` | starts the program again from address 0; the variables are cleared, WORLD, VEG and TEXT keep what they hold |
| `pairs()`, `save_id()`, `save_len()` | table of the packed byte pairs (see "Strings"); checksum of the names and sizes of all `persist` variables, and how many words they are: a saved game fits only if both agree |

## Strings

A string literal is the address of packed text among the constants: two bytes per word, low byte first, 0 at the end.

Constants live in four places, and `ldc(a)` reads them all: tables that are read often go behind the variables in the data memory (0x7000 + word), text behind them and then into the spare bits of the
picture memory (0x6000 + word: block RAM is 36 bits wide, pictures need 32), everything else into the code memory. The compiler therefore also writes the first digit of every line of `mem/gfx_b0..3.mem`;
run it after `tools/build_assets.py`.
`T("Hello", "你好")` picks the literal of the language chosen at compile time.

Byte codes: 0x20..0x7E ASCII; 0x0A line break; 0x10..0x1F switch to text style 0..15 (written `\s0` .. `\sF`); 0x80..0xFF narrow symbol with that glyph code;
0x01..0x07 followed by one more byte: wide glyph with code `(first << 8) | second`.
If a program uses the built-in function `pairs()`, all text is packed: the most frequent pairs of bytes are replaced by one byte from `PAIR0` (0x90) on, and `ldc(pairs() + b)` is what byte b stands for
(first byte in the low half). The first of the two is always a plain byte, the second may be a code again. `game/lib/text.pin: flow()` shows how to read it; it saves a fifth of the Chinese and a third of the English text.
The compiler assigns glyph codes to all non-ASCII characters it meets and writes their Unicode values to `mem/cptable.mem[code-128]`. East Asian wide characters get codes ≥ 256.

## How code is generated

Stack code, one 18-bit word per instruction. Optimisations: constant folding, strength reduction of `* / %` by powers of two, `ADDI ANDI EQI LTI INCL SHLI MULI` forms,
`TEE` instead of store + load, jump threading, tail calls, `RET` merged into the previous ALU instruction, removal of unreachable code.

## Threads that share memory

An instruction of another thread can come between any two instructions of this one. A single load or store is safe; `count += 1` on a global is not, if several threads do it.
The compiler knows which threads can reach a function. `op=`, `++` and `--` on globals that more than one thread writes are therefore wrapped in `LOCK` ... `UNLK` automatically; nothing has to be written.
Registers and `ENT` fields are not covered: every entity should belong to one thread.
For longer sequences there is a statement:

```c
lock {                         // one lock for the whole machine: keep it short, never wait() inside
  if (coins >= price) { coins -= price; give(item); }
}
```

## Trying programs without RTL

`tools/iss.py` contains a simulator for the compiled code (class `Machine`), used by `tb/pinch_test.py` and by the comparison of `claw_core` with the reference.
