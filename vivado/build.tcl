# CLAWD.OS - synthesis, implementation, reports and bitstream (non-project flow).
#
#   vivado -mode batch -source vivado/build.tcl
#   vivado -mode batch -source vivado/build.tcl -tclargs clk=100 n_part=1024 tag=big
#
# Options (key=value):
#   clk=80          system clock in MHz, a multiple of 10 from 60 to 120
#   n_part=512      particles         n_life=384      creatures
#   code_k=20       gfx_k=14          world_k=12      (memories in units of 1024 words)
#   baud=6          power-up baud rate index of uart_phy (6 = 2 Mbaud)
#   mem=mem         folder with the memory images, e.g. of the other language; what is missing there is taken from mem/
#   part=...        default xc7a35ticsg324-1L (the part of the Arty A7-35T)
#   synth_only=1    stop after synthesis      tag=name  output folder name
#   threads=8       CPU threads               out=...   output folder, instead of vivado/out/<tag>
#   netlist=1       write the finished netlist as well, for sim/board.sh
#
# Results go to vivado/out/<tag>/: clawd_os.bit, clawd_os.bin, rpt_*.txt, *.dcp, summary.txt
# The script never touches the board. See vivado/program.tcl.

set root [file normalize [file join [file dirname [file normalize [info script]]] ..]]
array set opt {
  clk 80 n_part 512 n_life 384 code_k 20 gfx_k 14 world_k 12 baud 6
  part xc7a35ticsg324-1L synth_only 0 tag {} threads 8 out {} netlist 0 mem mem
}
foreach a $argv {
  if {![regexp {^([a-z_]+)=(.*)$} $a -> k v] || ![info exists opt($k)]} {
    puts "ERROR: unknown option '$a'. Known: [lsort [array names opt]]"
    exit 1
  }
  set opt($k) $v
}
if {$opt(clk) % 10 != 0 || $opt(clk) < 60 || $opt(clk) > 120} {
  puts "ERROR: clk must be a multiple of 10 from 60 to 120 (the MMCM setting depends on it)"
  exit 1
}
if {$opt(tag) eq ""} { set opt(tag) "clk$opt(clk)_p$opt(n_part)_l$opt(n_life)" }
if {$opt(gfx_k) < 14 || $opt(gfx_k) > 16} { puts "ERROR: gfx_k must be 14, 15 or 16 (constants of the scripts live in its spare bits)"; exit 1 }
set out [expr {$opt(out) ne "" ? $opt(out) : [file join $root vivado out $opt(tag)]}]
file mkdir $out
set t0 [clock seconds]

# --- memory images -------------------------------------------------------------
# Synthesis reads them with $readmemh; a missing file would only give a warning and
# an empty memory, so check here.
set need {data.mem cptable.mem pal_rg.mem pal_b.mem vidtab.mem life_forms.mem}
array set depth {}
foreach {name k} [list code $opt(code_k) gfx $opt(gfx_k) world $opt(world_k)] {
  for {set i 0} {$i * 4 < $k} {incr i} {
    lappend need "${name}_b$i.mem"
    set depth(${name}_b$i.mem) [expr {min(4, $k - $i * 4) * 1024}]
  }
}
set memdir [file join $out mem]
file mkdir $memdir
foreach f $need {
  set src [file join $root $opt(mem) $f]
  if {![file exists $src]} { set src [file join $root mem $f] }
  if {![file exists $src]} {
    puts "ERROR: mem/$f is missing. Run tools/build_assets.py and tools/pinch.py first (see README)."
    exit 1
  }
  # The images are written for the default sizes; cut or fill them for this configuration
  set fh [open $src]
  set lines [split [string trimright [read $fh]] "\n"]
  close $fh
  if {[info exists depth($f)]} {
    if {[llength $lines] > $depth($f)} {
      foreach l [lrange $lines $depth($f) end] {
        if {![regexp {^0*$} $l]} { puts "ERROR: the contents of mem/$f do not fit into this configuration"; exit 1 }
      }
      set lines [lrange $lines 0 [expr {$depth($f) - 1}]]
    }
    while {[llength $lines] < $depth($f)} { lappend lines 0 }
  }
  set fh [open [file join $memdir $f] w]
  puts $fh [join $lines "\n"]
  close $fh
}
set fh [open [file join $out mem_path.svh] w]
puts $fh "`define MEM_PATH \"$memdir/\""
close $fh

# --- synthesis -------------------------------------------------------------------
set_param general.maxThreads $opt(threads)
create_project -in_memory -part $opt(part)
set_property target_language Verilog [current_project]

read_verilog -sv [list \
  [file join $root rtl gen regs_pkg.sv] [file join $root rtl gen isa_pkg.sv] [file join $root rtl clawd_pkg.sv]]
foreach d {common core engines video term io top} {
  read_verilog -sv [lsort [glob [file join $root rtl $d *.sv]]]
}
read_xdc [file join $root constraints arty_a7_35t.xdc]

synth_design -top clawd_top -part $opt(part) -include_dirs $out \
  -flatten_hierarchy rebuilt -directive Default \
  -generic CLK_MHZ=$opt(clk) -generic N_PART=$opt(n_part) -generic N_LIFE=$opt(n_life) \
  -generic CODE_K=$opt(code_k) -generic GFX_K=$opt(gfx_k) \
  -generic WORLD_K=$opt(world_k) -generic BAUD_DEF=$opt(baud)
write_checkpoint -force [file join $out post_synth.dcp]
report_utilization -file [file join $out rpt_synth_utilization.txt]
report_utilization -hierarchical -hierarchical_depth 4 -file [file join $out rpt_synth_hierarchy.txt]
report_ram_utilization -file [file join $out rpt_synth_ram.txt]
report_timing_summary -max_paths 10 -file [file join $out rpt_synth_timing.txt]

proc used {type} {
  # Count placed or synthesised cells of one kind
  switch $type {
    lut  { set f {REF_NAME =~ LUT* || REF_NAME =~ RAM*X1* || REF_NAME =~ RAM32* || REF_NAME =~ RAM64* || REF_NAME =~ SRL*} }
    ff   { set f {REF_NAME =~ FD* || REF_NAME =~ LD*} }
    dsp  { set f {REF_NAME == DSP48E1} }
    b36  { set f {REF_NAME == RAMB36E1} }
    b18  { set f {REF_NAME == RAMB18E1} }
  }
  return [llength [get_cells -hierarchical -quiet -filter $f]]
}
proc summary {path stage} {
  global opt
  set fh [open $path w]
  puts $fh "CLAWD.OS build summary ($stage)"
  puts $fh "date        [clock format [clock seconds] -format {%Y-%m-%d %H:%M}]"
  puts $fh "vivado      [version -short]   part $opt(part)"
  foreach k {clk n_part n_life code_k gfx_k world_k baud} { puts $fh [format "%-11s %s" $k $opt($k)] }
  set wns [get_property SLACK [get_timing_paths -quiet -setup -max_paths 1]]
  set whs [get_property SLACK [get_timing_paths -quiet -hold  -max_paths 1]]
  puts $fh "WNS         $wns ns   WHS $whs ns"
  if {[string is double -strict $wns]} {
    puts $fh [format "Fmax        %.1f MHz (from the worst setup path)" [expr {1000.0 / (1000.0 / $opt(clk) - $wns)}]]
  }
  puts $fh "FF cells    [used ff] of 41600"
  puts $fh "DSP48E1     [used dsp] of 90"
  puts $fh "RAMB36E1    [used b36]   RAMB18E1 [used b18]   (50 RAMB36 or 100 RAMB18)"
  puts $fh "LUTs        see the utilization report (LUT pairs are combined there)"
  close $fh
  return $wns
}

if {$opt(synth_only)} {
  summary [file join $out summary.txt] synthesis
  puts "Synthesis finished in [expr {[clock seconds]-$t0}] s. Reports: $out"
  exit 0
}

# --- implementation ----------------------------------------------------------------
opt_design
place_design -directive Explore
phys_opt_design -directive AggressiveExplore
route_design -directive Explore
if {[get_property SLACK [get_timing_paths -setup -max_paths 1]] < 0} { phys_opt_design -directive AggressiveExplore }
write_checkpoint -force [file join $out post_route.dcp]

report_timing_summary -max_paths 20 -report_unconstrained -file [file join $out rpt_timing.txt]
report_utilization -file [file join $out rpt_utilization.txt]
report_utilization -hierarchical -hierarchical_depth 4 -file [file join $out rpt_hierarchy.txt]
report_ram_utilization -file [file join $out rpt_ram.txt]
report_power -file [file join $out rpt_power.txt]
report_drc -file [file join $out rpt_drc.txt]
report_methodology -file [file join $out rpt_methodology.txt]
report_cdc -details -file [file join $out rpt_cdc.txt]
report_clock_utilization -file [file join $out rpt_clocks.txt]
report_design_analysis -logic_level_distribution -file [file join $out rpt_logic_levels.txt]

if {$opt(netlist)} { write_verilog -force -mode funcsim [file join $out netlist.v] }
set wns [summary [file join $out summary.txt] "after routing"]
write_bitstream -force -bin_file [file join $out clawd_os.bit]

set fh [open [file join $out summary.txt]]; puts [read $fh]; close $fh
puts "Finished in [expr {[clock seconds]-$t0}] s. Results: $out"
if {$wns < 0} {
  puts "WARNING: timing is NOT met (WNS $wns ns). Do not trust this bitstream; build with a lower clk= value."
  exit 2
}
exit 0
