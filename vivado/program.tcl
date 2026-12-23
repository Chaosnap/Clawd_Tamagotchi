# Loads a bitstream into the FPGA through JTAG. This is volatile: the board forgets it at
# power-off, and the flash is not touched.
#
#   vivado -mode batch -source vivado/program.tcl
#   vivado -mode batch -source vivado/program.tcl -tclargs bit=vivado/out/<tag>/clawd_os.bit
#   ... xvc=host.docker.internal:3721   open a Xilinx Virtual Cable instead of a local cable
#   ... hw=localhost:3121               hw_server to use

set root [file normalize [file join [file dirname [file normalize [info script]]] ..]]
array set opt {bit {} xvc {} hw localhost:3121}
foreach a $argv {
  if {![regexp {^([a-z_]+)=(.*)$} $a -> k v] || ![info exists opt($k)]} { puts "ERROR: unknown option '$a'"; exit 1 }
  set opt($k) $v
}
if {$opt(bit) eq ""} {
  # newest build
  set newest 0
  foreach f [glob -nocomplain [file join $root vivado out * clawd_os.bit]] {
    if {[file mtime $f] > $newest} { set newest [file mtime $f]; set opt(bit) $f }
  }
}
if {$opt(bit) eq "" || ![file exists $opt(bit)]} { puts "ERROR: no bitstream found, run vivado/build.tcl first"; exit 1 }

open_hw_manager
connect_hw_server -url $opt(hw)
if {$opt(xvc) ne ""} { open_hw_target -xvc_url $opt(xvc) }

# Cables may need a few seconds to appear
set dev ""
for {set i 0} {$i < 10 && $dev eq ""} {incr i} {
  if {$opt(xvc) eq ""} {
    catch {refresh_hw_server -quiet}
    foreach t [get_hw_targets -quiet] {
      catch {close_hw_target -quiet}
      if {[catch {open_hw_target -quiet $t}]} continue
      set dev [lindex [get_hw_devices -quiet xc7a35t*] 0]
      if {$dev ne ""} break
    }
  } else {
    set dev [lindex [get_hw_devices -quiet xc7a35t*] 0]
  }
  if {$dev eq ""} { after 1000 }
}
if {$dev eq ""} {
  puts "ERROR: no xc7a35t found. Visible cables: [get_hw_targets -quiet]"
  puts "       Is the board plugged in, and does the XVC bridge run for arty_a7_35t?"
  exit 1
}
current_hw_device $dev
set_property PROGRAM.FILE $opt(bit) $dev
program_hw_devices $dev
puts "Loaded $opt(bit) into $dev (volatile)."
close_hw_manager
exit 0
