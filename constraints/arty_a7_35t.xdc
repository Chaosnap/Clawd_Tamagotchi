## CLAWD.OS - Digilent Arty A7-35T
## Pins and I/O standards from the official Arty-A7-35-Master.xdc (Digilent digilent-xdc).

## 100 MHz oscillator. The MMCM output clock is derived automatically.
set_property -dict { PACKAGE_PIN E3 IOSTANDARD LVCMOS33 } [get_ports CLK100MHZ]
create_clock -add -name sys_clk_pin -period 10.00 -waveform {0 5} [get_ports CLK100MHZ]

## Red RESET button (active low)
set_property -dict { PACKAGE_PIN C2 IOSTANDARD LVCMOS33 } [get_ports ck_rst]

## Slide switches
set_property -dict { PACKAGE_PIN A8  IOSTANDARD LVCMOS33 } [get_ports {sw[0]}]
set_property -dict { PACKAGE_PIN C11 IOSTANDARD LVCMOS33 } [get_ports {sw[1]}]
set_property -dict { PACKAGE_PIN C10 IOSTANDARD LVCMOS33 } [get_ports {sw[2]}]
set_property -dict { PACKAGE_PIN A10 IOSTANDARD LVCMOS33 } [get_ports {sw[3]}]

## Push buttons
set_property -dict { PACKAGE_PIN D9 IOSTANDARD LVCMOS33 } [get_ports {btn[0]}]
set_property -dict { PACKAGE_PIN C9 IOSTANDARD LVCMOS33 } [get_ports {btn[1]}]
set_property -dict { PACKAGE_PIN B9 IOSTANDARD LVCMOS33 } [get_ports {btn[2]}]
set_property -dict { PACKAGE_PIN B8 IOSTANDARD LVCMOS33 } [get_ports {btn[3]}]

## Green LEDs LD4..LD7
set_property -dict { PACKAGE_PIN H5  IOSTANDARD LVCMOS33 } [get_ports {led[0]}]
set_property -dict { PACKAGE_PIN J5  IOSTANDARD LVCMOS33 } [get_ports {led[1]}]
set_property -dict { PACKAGE_PIN T9  IOSTANDARD LVCMOS33 } [get_ports {led[2]}]
set_property -dict { PACKAGE_PIN T10 IOSTANDARD LVCMOS33 } [get_ports {led[3]}]

## RGB LEDs LD0..LD3
set_property -dict { PACKAGE_PIN E1 IOSTANDARD LVCMOS33 } [get_ports led0_b]
set_property -dict { PACKAGE_PIN F6 IOSTANDARD LVCMOS33 } [get_ports led0_g]
set_property -dict { PACKAGE_PIN G6 IOSTANDARD LVCMOS33 } [get_ports led0_r]
set_property -dict { PACKAGE_PIN G4 IOSTANDARD LVCMOS33 } [get_ports led1_b]
set_property -dict { PACKAGE_PIN J4 IOSTANDARD LVCMOS33 } [get_ports led1_g]
set_property -dict { PACKAGE_PIN G3 IOSTANDARD LVCMOS33 } [get_ports led1_r]
set_property -dict { PACKAGE_PIN H4 IOSTANDARD LVCMOS33 } [get_ports led2_b]
set_property -dict { PACKAGE_PIN J2 IOSTANDARD LVCMOS33 } [get_ports led2_g]
set_property -dict { PACKAGE_PIN J3 IOSTANDARD LVCMOS33 } [get_ports led2_r]
set_property -dict { PACKAGE_PIN K2 IOSTANDARD LVCMOS33 } [get_ports led3_b]
set_property -dict { PACKAGE_PIN H6 IOSTANDARD LVCMOS33 } [get_ports led3_g]
set_property -dict { PACKAGE_PIN K1 IOSTANDARD LVCMOS33 } [get_ports led3_r]

## USB-UART bridge (names as seen from the PC side of the bridge)
set_property -dict { PACKAGE_PIN D10 IOSTANDARD LVCMOS33 DRIVE 8 SLEW FAST } [get_ports uart_rxd_out]
set_property -dict { PACKAGE_PIN A9  IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports uart_txd_in]

## Quad SPI flash. Its clock (CCLK) has no user pin: it is driven through STARTUPE2.
set_property -dict { PACKAGE_PIN L13 IOSTANDARD LVCMOS33 } [get_ports qspi_cs]
set_property -dict { PACKAGE_PIN K17 IOSTANDARD LVCMOS33 } [get_ports {qspi_dq[0]}]
set_property -dict { PACKAGE_PIN K18 IOSTANDARD LVCMOS33 PULLUP TRUE } [get_ports {qspi_dq[1]}]
set_property -dict { PACKAGE_PIN L14 IOSTANDARD LVCMOS33 } [get_ports {qspi_dq[2]}]
set_property -dict { PACKAGE_PIN M14 IOSTANDARD LVCMOS33 } [get_ports {qspi_dq[3]}]

## Timing exceptions.
## Human-speed inputs and lights: synchronised in rtl/io, no timing relation to the clock.
set_false_path -from [get_ports {btn[*] sw[*] ck_rst}]
set_false_path -to   [get_ports {led[*] led0_* led1_* led2_* led3_*}]
## UART: asynchronous by nature, the receiver synchronises and oversamples.
set_false_path -from [get_ports uart_txd_in]
set_false_path -to   [get_ports uart_rxd_out]
## Save flash: 10 MHz SPI generated in logic. Data change half an SPI period (at least 40 ns)
## before the edge that samples them, so the pins only need a loose bound; the answer goes through a synchroniser.
set_max_delay -datapath_only -from [get_clocks -of_objects [get_pins u_mmcm/CLKOUT0]] -to [get_ports {qspi_cs qspi_dq[0]}] 20.0
set_false_path -from [get_ports {qspi_dq[1]}]

## Configuration: 3.3 V bank, compressed image
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
set_property BITSTREAM.CONFIG.CONFIGRATE 33 [current_design]
## One data line: slower to start (0.4 s) than four, but it does not depend on the quad enable bit of the flash.
set_property BITSTREAM.CONFIG.SPI_BUSWIDTH 1 [current_design]
