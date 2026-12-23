// Behavioural stand-ins for the Xilinx primitives used by clawd_top.
// Simulation only; Vivado uses its own library cells.
`timescale 1ns / 1ps
`default_nettype none
/* verilator lint_off DECLFILENAME */
/* verilator lint_off UNUSEDSIGNAL */
/* verilator lint_off UNDRIVEN */
module MMCME2_BASE #(
  parameter real CLKIN1_PERIOD    = 10.0,
  parameter int  DIVCLK_DIVIDE    = 1,
  parameter real CLKFBOUT_MULT_F  = 8.0,
  parameter real CLKOUT0_DIVIDE_F = 10.0
) (
  input  wire  CLKIN1, CLKFBIN, PWRDWN, RST,
  output logic CLKOUT0, LOCKED,
  output wire  CLKFBOUT, CLKFBOUTB, CLKOUT0B, CLKOUT1, CLKOUT1B, CLKOUT2, CLKOUT2B, CLKOUT3, CLKOUT3B, CLKOUT4, CLKOUT5, CLKOUT6
);
  localparam real HALF = CLKIN1_PERIOD * DIVCLK_DIVIDE * CLKOUT0_DIVIDE_F / CLKFBOUT_MULT_F / 2.0;
  assign CLKFBOUT = CLKIN1;
  initial begin
    CLKOUT0 = 1'b0;
    LOCKED  = 1'b0;
    #200;
    forever begin
      #(HALF) CLKOUT0 = ~CLKOUT0;
      LOCKED = 1'b1;
    end
  end
endmodule

module BUFG (input wire I, output wire O);
  assign O = I;
endmodule

module IOBUF (inout wire IO, input wire I, input wire T, output wire O);
  assign IO = T ? 1'bz : I;
  assign O  = IO;
endmodule

// Like the real cell, the first three clocks after configuration are lost.
module STARTUPE2 #(
  parameter PROG_USR = "FALSE"
) (
  input  wire CLK, GSR, GTS, KEYCLEARB, PACK, USRCCLKO, USRCCLKTS, USRDONEO, USRDONETS,
  output wire CFGCLK, CFGMCLK, EOS, PREQ
);
  logic [1:0] lost;
  initial lost = 2'd0;
  wire        cclk;                  // observed by the flash model of the testbench
  always @(negedge USRCCLKO) if (lost != 2'd3) lost <= lost + 2'd1;
  assign cclk = USRCCLKO && lost == 2'd3;
  assign EOS  = 1'b1;
endmodule
/* verilator lint_on UNDRIVEN */
/* verilator lint_on UNUSEDSIGNAL */
/* verilator lint_on DECLFILENAME */
`default_nettype wire
