#!/usr/bin/env bash
# Copies what Vivado needs into the folder that the Vivado container mounts, and brings
# reports and bitstreams back. Run on the Mac, by hand; nothing else in this project calls it.
#   vivado/sync.sh          project -> ~/Downloads/Vivado/ClawdOS (a new folder of its own)
#   vivado/sync.sh back     vivado/out (reports, bitstream) -> project
# Another folder: CLAWD_VIVADO_DIR=/path vivado/sync.sh
#
# It writes only inside that one folder, and only if the folder is new, empty, or was made
# by this script (marker file). Start scripts, other projects and the container are not touched.
set -eu
src=$(cd "$(dirname "$0")/.." && pwd)
dst=${CLAWD_VIVADO_DIR:-$HOME/Downloads/Vivado/ClawdOS}
mark=.clawdos-sync
if [ -d "$dst" ] && [ ! -e "$dst/$mark" ] && [ -n "$(ls -A "$dst")" ]; then
  echo "refusing: $dst already holds files that were not put there by this script" >&2
  exit 1
fi
if [ "${1:-}" = back ]; then
  [ -d "$dst/vivado/out" ] || { echo "no results in $dst/vivado/out yet" >&2; exit 1; }
  mkdir -p "$src/vivado/out"
  rsync -a --exclude '*.dcp' "$dst/vivado/out/" "$src/vivado/out/"
  echo "reports and bitstreams copied to $src/vivado/out"
else
  mkdir -p "$dst"
  echo "made by ClawdOS/vivado/sync.sh; rtl, mem and constraints in here are overwritten by it" > "$dst/$mark"
  for d in rtl mem constraints; do rsync -a --delete "$src/$d/" "$dst/$d/"; done
  rsync -a --exclude out "$src/vivado/" "$dst/vivado/"
  echo "copied to $dst"
  echo "in the container:  cd ClawdOS && vivado -mode batch -source vivado/build.tcl"
fi
