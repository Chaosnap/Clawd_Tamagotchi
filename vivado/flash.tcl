# Writes CLAWD.OS into the SPI configuration flash, so that the board starts it at power-on.
# PERSISTENT: replaces whatever design the flash holds now. The save region (last 512 KB)
# is kept, because only the sectors of the image are erased.
#
# The script does nothing without the confirmation argument:
#   vivado -mode batch -source vivado/flash.tcl -tclargs confirm=WRITE-FLASH mem=<flash part>
#
# mem= must match the chip on YOUR board; read the marking. Common on the Arty A7-35T:
#   s25fl128sxxxxxx0-spi-x1_x2_x4     (Spansion/Infineon S25FL128S)
#   mt25ql128-spi-x1_x2_x4            (Micron N25Q128A / MT25QL128)
# Other options: bin=vivado/out/<tag>/clawd_os.bin  hw=localhost:3121  xvc=host:port

set root [file normalize [file join [file dirname [file normalize [info script]]] ..]]
array set opt {confirm {} mem {} bin {} xvc {} hw localhost:3121}
foreach a $argv {
  if {![regexp {^([a-z_]+)=(.*)$} $a -> k v] || ![info exists opt($k)]} { puts "ERROR: unknown option '$a'"; exit 1 }
  set opt($k) $v
}
if {$opt(confirm) ne "WRITE-FLASH"} {
  puts "Nothing was written. This script overwrites the configuration flash permanently."
  puts "Read the header of vivado/flash.tcl, then add: confirm=WRITE-FLASH mem=<flash part>"
  exit 1
}
if {$opt(mem) eq ""} { puts "ERROR: mem=<flash part> is required, see the header of this file"; exit 1 }
if {$opt(bin) eq ""} {
  set newest 0
  foreach f [glob -nocomplain [file join $root vivado out * clawd_os.bin]] {
    if {[file mtime $f] > $newest} { set newest [file mtime $f]; set opt(bin) $f }
  }
}
if {$opt(bin) eq "" || ![file exists $opt(bin)]} { puts "ERROR: no clawd_os.bin found, run vivado/build.tcl first"; exit 1 }
if {[file size $opt(bin)] > 0xF80000} { puts "ERROR: image would reach the save region"; exit 1 }

open_hw_manager
connect_hw_server -url $opt(hw)
if {$opt(xvc) ne ""} { open_hw_target -xvc_url $opt(xvc) } else { open_hw_target }
set dev [lindex [get_hw_devices -quiet xc7a35t*] 0]
if {$dev eq ""} { puts "ERROR: no xc7a35t found. Visible cables: [get_hw_targets -quiet]"; exit 1 }
current_hw_device $dev
set part [lindex [get_cfgmem_parts $opt(mem)] 0]
if {$part eq ""} { puts "ERROR: unknown flash part '$opt(mem)'"; exit 1 }
create_hw_cfgmem -hw_device $dev $part
set cfg [current_hw_cfgmem]
set_property PROGRAM.FILES [list $opt(bin)] $cfg
set_property PROGRAM.ADDRESS_RANGE {use_file} $cfg
set_property PROGRAM.UNUSED_PIN_TERMINATION {pull-none} $cfg
set_property PROGRAM.BLANK_CHECK 0 $cfg
set_property PROGRAM.ERASE 1 $cfg
set_property PROGRAM.CFG_PROGRAM 1 $cfg
set_property PROGRAM.VERIFY 1 $cfg
# Vivado reaches the flash through a small helper design in the FPGA
create_hw_bitstream -hw_device $dev [get_property PROGRAM.HW_CFGMEM_BITFILE $dev]
program_hw_devices $dev
program_hw_cfgmem -hw_cfgmem $cfg
boot_hw_device $dev
puts "Flash written and verified: $opt(bin). The board now starts CLAWD.OS by itself."
close_hw_manager
exit 0
