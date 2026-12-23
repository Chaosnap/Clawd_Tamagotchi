#!/usr/bin/env bash
# Lints RTL modules with Verilator (-Wall) and Icarus, all in parallel.
#   sim/lint.sh                 every module under rtl/
#   sim/lint.sh claw_core ...   only the named modules
# Exit code 0 only if both tools are clean for every module.
cd "$(dirname "$0")/.." || exit 2
PKG=(rtl/gen/regs_pkg.sv rtl/gen/isa_pkg.sv rtl/clawd_pkg.sv)
LIBV=(); for d in rtl/common rtl/core rtl/engines rtl/video rtl/term rtl/io rtl/top; do LIBV+=(-y "$d"); done
# Icarus 13 loses package constants in modules found through -y, so its files are listed:
# the module, its parts (<module>_<part>.sv) and rtl/common; everything for the whole machine.
icarus_files() {
  case "$1" in
    clawd_core) find rtl -name '*.sv' ! -name '*_pkg.sv' ! -name clawd_top.sv ;;
    clawd_top) find rtl sim/models -name '*.sv' ! -name '*_pkg.sv' ;;
    *) { find rtl/common -name '*.sv'; find rtl -name "$1.sv" -o -name "$1_*.sv"; } | sort -u ;;
  esac
}
OUT=$(mktemp -d "${TMPDIR:-/tmp}/clawd_lint.XXXXXX"); trap 'rm -rf "$OUT"' EXIT
FILES=()
if [ $# -gt 0 ]; then
  for m in "$@"; do f=$(find rtl -name "$m.sv" | head -1); [ -n "$f" ] && FILES+=("$f") || { echo "no module $m"; exit 2; }; done
else
  while IFS= read -r f; do FILES+=("$f"); done < <(find rtl -name '*.sv' ! -name '*_pkg.sv' | sort)
fi
for f in "${FILES[@]}"; do
  m=$(basename "$f" .sv)
  (
    X=(); [ "$m" = clawd_top ] && X=(--timing -Wno-TIMESCALEMOD sim/models/xilinx_prims.sv)
    verilator --lint-only -Wall -Wno-UNUSEDPARAM -Isim/inc "${LIBV[@]}" +libext+.sv "${PKG[@]}" --top-module "$m" "${X[@]+"${X[@]}"}" "$f" >"$OUT/$m.v" 2>&1; rv=$?
    iverilog -g2012 -Wall -Wno-timescale -Isim/inc -s "$m" -o /dev/null "${PKG[@]}" $(icarus_files "$m") 2>&1 \
      | grep -vE 'sorry: constant selects in always_\*|sensitive to all|vvp.tgt sorry: Case unique' >"$OUT/$m.i"
    if grep -qE 'error|syntax|warning' "$OUT/$m.i"; then ri=1; else ri=0; fi
    echo "$rv $ri" >"$OUT/$m.rc"
  ) &
done
wait
bad=0
for f in "${FILES[@]}"; do
  m=$(basename "$f" .sv); read -r rv ri <"$OUT/$m.rc"
  if [ "$rv" = 0 ] && [ "$ri" = 0 ]; then printf 'ok    %s\n' "$m"
  else bad=1; printf 'FAIL  %s\n' "$m"; [ "$rv" = 0 ] || head -40 "$OUT/$m.v"; [ "$ri" = 0 ] || head -20 "$OUT/$m.i"; fi
done
exit $bad
