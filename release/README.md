# Ready-made bitstreams for the Arty A7-35T

| File | Language |
|---|---|
| `clawd_os_zh.bit` | 中文 |
| `clawd_os_en.bit` | English |

Try it (the FPGA forgets it at power-off, nothing is overwritten):

```bash
openFPGALoader -b arty_a7_35t release/clawd_os_zh.bit
```

```bash
python3 tools/play.py --window
```

Start by itself at every power-on. **This overwrites the design that is in the board's flash now**; how to make a backup first: [guide, section 4](../docs/GUIDE.zh.md).

```bash
openFPGALoader -b arty_a7_35t -f --verify release/clawd_os_zh.bit
```

Saved games live in the last 512 KB of the flash, and writing a bitstream does not touch them.

| Version | What is new |
|---|---|
| 23 December 2026, 23:23 | Fishing: a fish no longer snaps the line within a fifth of a second when Space is held from the bite on. Saved games of the first version go on. |
| 23 December 2026, 21:25 | The first one |

Built with `vivado/build.tcl` from the sources in this repository (Vivado 2025.2, xc7a35ticsg324-1L, 80 MHz); reports: [`docs/reports`](../docs/reports). Checksums: `SHA256SUMS`.
