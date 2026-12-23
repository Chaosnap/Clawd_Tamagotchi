// Models of the Xilinx 7-series cells that Vivado builds clawd_top from: what they do at a clock edge, without delays.
// Together with the netlist that vivado/build.tcl writes (netlist=1) they show that the finished circuit does the same
// as the RTL, see sim/board.sh. After UG953 (libraries guide), UG473 (block RAM) and UG479 (DSP48E1).
// Simulation only. A setting that is not modelled stops the simulation.
`timescale 1ns / 1ps
/* verilator lint_off DECLFILENAME */
/* verilator lint_off MULTITOP */
/* verilator lint_off UNUSED */
/* verilator lint_off UNDRIVEN */
/* verilator lint_off WIDTH */
/* verilator lint_off MULTIDRIVEN */

module GND (output G); assign G = 1'b0; endmodule
module VCC (output P); assign P = 1'b1; endmodule

// ------------------------------------------------------------------------------------------------ logic
module LUT1 #(parameter [1:0]  INIT = 0) (output O, input I0);                     assign O = INIT[I0]; endmodule
module LUT2 #(parameter [3:0]  INIT = 0) (output O, input I0, I1);                 assign O = INIT[{I1, I0}]; endmodule
module LUT3 #(parameter [7:0]  INIT = 0) (output O, input I0, I1, I2);             assign O = INIT[{I2, I1, I0}]; endmodule
module LUT4 #(parameter [15:0] INIT = 0) (output O, input I0, I1, I2, I3);         assign O = INIT[{I3, I2, I1, I0}]; endmodule
module LUT5 #(parameter [31:0] INIT = 0) (output O, input I0, I1, I2, I3, I4);     assign O = INIT[{I4, I3, I2, I1, I0}]; endmodule
module LUT6 #(parameter [63:0] INIT = 0) (output O, input I0, I1, I2, I3, I4, I5); assign O = INIT[{I5, I4, I3, I2, I1, I0}]; endmodule
module LUT6_2 #(parameter [63:0] INIT = 0) (output O5, O6, input I0, I1, I2, I3, I4, I5);
  assign O6 = INIT[{I5, I4, I3, I2, I1, I0}];
  assign O5 = INIT[{1'b0, I4, I3, I2, I1, I0}];
endmodule
module MUXF7 (output O, input I0, I1, S); assign O = S ? I1 : I0; endmodule
module MUXF8 (output O, input I0, I1, S); assign O = S ? I1 : I0; endmodule
module CARRY4 (output [3:0] CO, O, input CI, CYINIT, input [3:0] DI, S);
  wire c0 = CI | CYINIT, c1 = S[0] ? c0 : DI[0], c2 = S[1] ? c1 : DI[1], c3 = S[2] ? c2 : DI[2], c4 = S[3] ? c3 : DI[3];
  assign CO = {c4, c3, c2, c1};
  assign O  = S ^ {c3, c2, c1, c0};
endmodule

// ------------------------------------------------------------------------------------------------ flip-flops
module FDRE #(parameter [0:0] INIT = 0, IS_C_INVERTED = 0, IS_D_INVERTED = 0, IS_R_INVERTED = 0) (output reg Q, input C, CE, D, R);
  initial begin Q = INIT; if (IS_C_INVERTED) $fatal(1, "falling clock edge"); end
  always @(posedge C) if (R ^ IS_R_INVERTED) Q <= 1'b0; else if (CE) Q <= D ^ IS_D_INVERTED;
endmodule
module FDSE #(parameter [0:0] INIT = 1, IS_C_INVERTED = 0, IS_D_INVERTED = 0, IS_S_INVERTED = 0) (output reg Q, input C, CE, D, S);
  initial begin Q = INIT; if (IS_C_INVERTED) $fatal(1, "falling clock edge"); end
  always @(posedge C) if (S ^ IS_S_INVERTED) Q <= 1'b1; else if (CE) Q <= D ^ IS_D_INVERTED;
endmodule
module FDCE #(parameter [0:0] INIT = 0, IS_C_INVERTED = 0, IS_CLR_INVERTED = 0, IS_D_INVERTED = 0) (output reg Q, input C, CE, CLR, D);
  wire clr = CLR ^ IS_CLR_INVERTED;
  initial begin Q = INIT; if (IS_C_INVERTED) $fatal(1, "falling clock edge"); end
  always @(posedge C or posedge clr) if (clr) Q <= 1'b0; else if (CE) Q <= D ^ IS_D_INVERTED;
endmodule
module FDPE #(parameter [0:0] INIT = 1, IS_C_INVERTED = 0, IS_D_INVERTED = 0, IS_PRE_INVERTED = 0) (output reg Q, input C, CE, D, PRE);
  wire pre = PRE ^ IS_PRE_INVERTED;
  initial begin Q = INIT; if (IS_C_INVERTED) $fatal(1, "falling clock edge"); end
  always @(posedge C or posedge pre) if (pre) Q <= 1'b1; else if (CE) Q <= D ^ IS_D_INVERTED;
endmodule
module SRL16E #(parameter [15:0] INIT = 0, parameter [0:0] IS_CLK_INVERTED = 0) (output Q, input A0, A1, A2, A3, CE, CLK, D);
  reg [15:0] s;
  initial begin s = INIT; if (IS_CLK_INVERTED) $fatal(1, "falling clock edge"); end
  assign Q = s[{A3, A2, A1, A0}];
  always @(posedge CLK) if (CE) s <= {s[14:0], D};
endmodule
module SRLC32E #(parameter [31:0] INIT = 0, parameter [0:0] IS_CLK_INVERTED = 0) (output Q, Q31, input [4:0] A, input CE, CLK, D);
  reg [31:0] s;
  initial begin s = INIT; if (IS_CLK_INVERTED) $fatal(1, "falling clock edge"); end
  assign Q = s[A];
  assign Q31 = s[31];
  always @(posedge CLK) if (CE) s <= {s[30:0], D};
endmodule

// ------------------------------------------------------------------------------------------------ LUT RAM
module RAMD32 #(parameter [31:0] INIT = 0, parameter [0:0] IS_CLK_INVERTED = 0) (
  output O, input CLK, I, RADR0, RADR1, RADR2, RADR3, RADR4, WADR0, WADR1, WADR2, WADR3, WADR4, WE);
  reg [31:0] m;
  initial begin m = INIT; if (IS_CLK_INVERTED) $fatal(1, "falling clock edge"); end
  assign O = m[{RADR4, RADR3, RADR2, RADR1, RADR0}];
  always @(posedge CLK) if (WE) m[{WADR4, WADR3, WADR2, WADR1, WADR0}] <= I;
endmodule
module RAMS32 #(parameter [31:0] INIT = 0, parameter [0:0] IS_CLK_INVERTED = 0) (output O, input ADR0, ADR1, ADR2, ADR3, ADR4, CLK, I, WE);
  RAMD32 #(.INIT(INIT), .IS_CLK_INVERTED(IS_CLK_INVERTED)) m (.O(O), .CLK(CLK), .I(I), .RADR0(ADR0), .RADR1(ADR1), .RADR2(ADR2), .RADR3(ADR3), .RADR4(ADR4),
    .WADR0(ADR0), .WADR1(ADR1), .WADR2(ADR2), .WADR3(ADR3), .WADR4(ADR4), .WE(WE));
endmodule
module RAMD64E #(parameter [63:0] INIT = 0, parameter [0:0] IS_CLK_INVERTED = 0, parameter [1:0] RAM_ADDRESS_MASK = 0, RAM_ADDRESS_SPACE = 0) (
  output O, input CLK, I, RADR0, RADR1, RADR2, RADR3, RADR4, RADR5, WADR0, WADR1, WADR2, WADR3, WADR4, WADR5, WADR6, WADR7, WE);
  reg [63:0] m;
  initial begin m = INIT; if (IS_CLK_INVERTED) $fatal(1, "falling clock edge"); end
  assign O = m[{RADR5, RADR4, RADR3, RADR2, RADR1, RADR0}];
  // one of up to four cells that share the upper address bits
  wire here = (WADR7 == RAM_ADDRESS_SPACE[1] || RAM_ADDRESS_MASK[1]) && (WADR6 == RAM_ADDRESS_SPACE[0] || RAM_ADDRESS_MASK[0]);
  always @(posedge CLK) if (WE && here) m[{WADR5, WADR4, WADR3, WADR2, WADR1, WADR0}] <= I;
endmodule
module RAMS64E #(parameter [63:0] INIT = 0, parameter [0:0] IS_CLK_INVERTED = 0, parameter [1:0] RAM_ADDRESS_MASK = 0, RAM_ADDRESS_SPACE = 0) (
  output O, input ADR0, ADR1, ADR2, ADR3, ADR4, ADR5, CLK, I, WADR6, WADR7, WE);
  RAMD64E #(.INIT(INIT), .IS_CLK_INVERTED(IS_CLK_INVERTED), .RAM_ADDRESS_MASK(RAM_ADDRESS_MASK), .RAM_ADDRESS_SPACE(RAM_ADDRESS_SPACE)) m (
    .O(O), .CLK(CLK), .I(I), .RADR0(ADR0), .RADR1(ADR1), .RADR2(ADR2), .RADR3(ADR3), .RADR4(ADR4), .RADR5(ADR5),
    .WADR0(ADR0), .WADR1(ADR1), .WADR2(ADR2), .WADR3(ADR3), .WADR4(ADR4), .WADR5(ADR5), .WADR6(WADR6), .WADR7(WADR7), .WE(WE));
endmodule
module RAM32M #(parameter [63:0] INIT_A = 0, INIT_B = 0, INIT_C = 0, INIT_D = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (
  output [1:0] DOA, DOB, DOC, DOD, input [4:0] ADDRA, ADDRB, ADDRC, ADDRD, input [1:0] DIA, DIB, DIC, DID, input WCLK, WE);
  reg [63:0] a, b, c, d;
  initial begin a = INIT_A; b = INIT_B; c = INIT_C; d = INIT_D; if (IS_WCLK_INVERTED) $fatal(1, "falling clock edge"); end
  assign DOA = a[{ADDRA, 1'b0} +: 2], DOB = b[{ADDRB, 1'b0} +: 2], DOC = c[{ADDRC, 1'b0} +: 2], DOD = d[{ADDRD, 1'b0} +: 2];
  always @(posedge WCLK) if (WE) begin
    a[{ADDRD, 1'b0} +: 2] <= DIA; b[{ADDRD, 1'b0} +: 2] <= DIB; c[{ADDRD, 1'b0} +: 2] <= DIC; d[{ADDRD, 1'b0} +: 2] <= DID;
  end
endmodule
module RAM64M #(parameter [63:0] INIT_A = 0, INIT_B = 0, INIT_C = 0, INIT_D = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (
  output DOA, DOB, DOC, DOD, input [5:0] ADDRA, ADDRB, ADDRC, ADDRD, input DIA, DIB, DIC, DID, WCLK, WE);
  reg [63:0] a, b, c, d;
  initial begin a = INIT_A; b = INIT_B; c = INIT_C; d = INIT_D; if (IS_WCLK_INVERTED) $fatal(1, "falling clock edge"); end
  assign DOA = a[ADDRA], DOB = b[ADDRB], DOC = c[ADDRC], DOD = d[ADDRD];
  always @(posedge WCLK) if (WE) begin a[ADDRD] <= DIA; b[ADDRD] <= DIB; c[ADDRD] <= DIC; d[ADDRD] <= DID; end
endmodule
module cell_lutram #(parameter A = 6, parameter [(1 << A) - 1:0] INIT = 0) (output DPO, SPO, input clk, we, d, input [A-1:0] a, dpra);
  reg [(1 << A) - 1:0] m;
  initial m = INIT;
  assign SPO = m[a], DPO = m[dpra];
  always @(posedge clk) if (we) m[a] <= d;
endmodule
module RAM32X1D #(parameter [31:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output DPO, SPO, input A0, A1, A2, A3, A4, D, DPRA0, DPRA1, DPRA2, DPRA3, DPRA4, WCLK, WE);
  cell_lutram #(5, INIT) m (DPO, SPO, WCLK, WE, D, {A4, A3, A2, A1, A0}, {DPRA4, DPRA3, DPRA2, DPRA1, DPRA0});
endmodule
module RAM64X1D #(parameter [63:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output DPO, SPO, input A0, A1, A2, A3, A4, A5, D, DPRA0, DPRA1, DPRA2, DPRA3, DPRA4, DPRA5, WCLK, WE);
  cell_lutram #(6, INIT) m (DPO, SPO, WCLK, WE, D, {A5, A4, A3, A2, A1, A0}, {DPRA5, DPRA4, DPRA3, DPRA2, DPRA1, DPRA0});
endmodule
module RAM128X1D #(parameter [127:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output DPO, SPO, input [6:0] A, input D, input [6:0] DPRA, input WCLK, WE);
  cell_lutram #(7, INIT) m (DPO, SPO, WCLK, WE, D, A, DPRA);
endmodule
module RAM32X1S #(parameter [31:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output O, input A0, A1, A2, A3, A4, D, WCLK, WE);
  cell_lutram #(5, INIT) m (, O, WCLK, WE, D, {A4, A3, A2, A1, A0}, 5'd0);
endmodule
module RAM64X1S #(parameter [63:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output O, input A0, A1, A2, A3, A4, A5, D, WCLK, WE);
  cell_lutram #(6, INIT) m (, O, WCLK, WE, D, {A5, A4, A3, A2, A1, A0}, 6'd0);
endmodule
module RAM128X1S #(parameter [127:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output O, input A0, A1, A2, A3, A4, A5, A6, D, WCLK, WE);
  cell_lutram #(7, INIT) m (, O, WCLK, WE, D, {A6, A5, A4, A3, A2, A1, A0}, 7'd0);
endmodule
module RAM256X1S #(parameter [255:0] INIT = 0, parameter [0:0] IS_WCLK_INVERTED = 0) (output O, input [7:0] A, input D, WCLK, WE);
  cell_lutram #(8, INIT) m (, O, WCLK, WE, D, A, 8'd0);
endmodule

// ------------------------------------------------------------------------------------------------ block RAM
// One array for both sizes: words of 64 data and 8 parity bits; a port sees a part of a word that is as wide as it is.
// A read that meets a write to the same bits from the other port is only defined if that port is READ_FIRST.
module cell_bram #(
  parameter A = 15,                                                                     // address bits: 32 K or 16 K data bits
  parameter integer RA = 0, WA = 0, RB = 0, WB = 0, QA = 0, QB = 0,                     // widths with parity, output registers
  parameter OLDA = 0, OLDB = 0, KEEPA = 0, KEEPB = 0,                                   // READ_FIRST, NO_CHANGE
  parameter [71:0] IA = 0, IB = 0, SA = 0, SB = 0,                                      // {parity, data} after power-up and after a reset
  parameter [(1 << A) - 1:0] D = 0, parameter [(1 << (A - 3)) - 1:0] P = 0
) (
  input clka, ena, rsta, rega, clra, input [A-1:0] aa, input [7:0] wea, input [71:0] dia, output [71:0] doa,
  input clkb, enb, rstb, regb, clrb, input [A-1:0] ab, input [7:0] web, input [71:0] dib, output [71:0] dob
);
  function integer bits(input integer w); bits = w == 72 ? 64 : w == 36 ? 32 : w == 18 ? 16 : w == 9 ? 8 : w; endfunction
  function [63:0] ones(input integer n); ones = n >= 64 ? ~64'd0 : (64'd1 << n) - 64'd1; endfunction
  localparam integer NRA = bits(RA), NWA = bits(WA), NRB = bits(RB), NWB = bits(WB);
  reg [71:0] m [0:(1 << (A - 6)) - 1];
  reg [71:0] la, lb, ra, rb;
  integer i, bad;
  initial begin
    for (i = 0; i < 1 << (A - 6); i = i + 1) m[i] = {P[i * 8 +: 8], D[i * 64 +: 64]};
    la = IA; lb = IB; ra = IA; rb = IB; bad = 0;
  end
  // what a port of n bits sees at this address, and what the word is after its write
  function [71:0] part(input [71:0] w, input [5:0] a, input integer n);
    reg [5:0] s; begin
      s = a & ~6'(n - 1);
      part = {n >= 8 ? 8'(w[71:64] >> s[5:3]) & 8'(ones(n / 8)) : 8'd0, (w[63:0] >> s) & ones(n)};
    end
  endfunction
  function [71:0] mask(input [5:0] a, input integer n, input [7:0] we);
    reg [5:0] s; reg [63:0] e; begin
      s = a & ~6'(n - 1);
      e = n < 8 ? (we[0] ? ones(n) : 64'd0) : {{8{we[7]}}, {8{we[6]}}, {8{we[5]}}, {8{we[4]}}, {8{we[3]}}, {8{we[2]}}, {8{we[1]}}, {8{we[0]}}} & ones(n);
      mask = {n >= 8 ? 8'(we & 8'(ones(n / 8))) << s[5:3] : 8'd0, e << s};
    end
  endfunction
  function [71:0] place(input [71:0] d, input [5:0] a, input integer n);
    reg [5:0] s; begin
      s = a & ~6'(n - 1);
      place = {n >= 8 ? 8'(d[71:64] << s[5:3]) : 8'd0, (d[63:0] & ones(n)) << s};
    end
  endfunction
  wire [71:0] ma = ena && WA != 0 ? mask(aa[5:0], NWA, wea) : 72'd0, mb = enb && WB != 0 ? mask(ab[5:0], NWB, web) : 72'd0;
  wire [71:0] pa = place(dia, aa[5:0], NWA), pb = place(dib, ab[5:0], NWB);
  wire        same = aa[A-1:6] == ab[A-1:6];
  wire [71:0] wa = m[aa[A-1:6]], wb = m[ab[A-1:6]];
  wire [71:0] na = OLDA ? wa : (wa & ~ma) | (pa & ma), nb = OLDB ? wb : (wb & ~mb) | (pb & mb);
  // undefined reads and double writes
  wire        clash_a = same && RA != 0 && !OLDB && |(mb & mask(aa[5:0], NRA, 8'hFF)), clash_b = same && RB != 0 && !OLDA && |(ma & mask(ab[5:0], NRB, 8'hFF));
  wire        clash_w = same && |(ma & mb);
  always @(posedge clka) begin
    if (ena) begin
      if (rsta) la <= SA; else if (RA != 0 && !(KEEPA && |ma)) la <= part(na, aa[5:0], NRA) ^ {72{clash_a}};
      if (|ma) m[aa[A-1:6]] <= (m[aa[A-1:6]] & ~ma) | (pa & ma);
      if (clash_a || clash_w) begin bad <= bad + 1; if (bad < 3) $display("%m: undefined access of port A at %h", aa); end
    end
    if (clra) ra <= SA; else if (rega) ra <= la;
  end
  always @(posedge clkb) begin
    if (enb) begin
      if (rstb) lb <= SB; else if (RB != 0 && !(KEEPB && |mb)) lb <= part(nb, ab[5:0], NRB) ^ {72{clash_b}};
      if (|mb) m[ab[A-1:6]] <= (((same ? ma : 72'd0) & pa) | (m[ab[A-1:6]] & ~(same ? ma : 72'd0))) & ~mb | (pb & mb);
      if (clash_b && !clash_a) begin if (bad < 3) $display("%m: undefined access of port B at %h", ab); end
    end
    if (clrb) rb <= SB; else if (regb) rb <= lb;
  end
  assign doa = QA ? ra : la, dob = QB ? rb : lb;
endmodule

module RAMB36E1 #(
  parameter integer DOA_REG = 0, DOB_REG = 0, READ_WIDTH_A = 0, READ_WIDTH_B = 0, WRITE_WIDTH_A = 0, WRITE_WIDTH_B = 0,
  parameter EN_ECC_READ = "FALSE", EN_ECC_WRITE = "FALSE", INIT_FILE = "NONE", RAM_EXTENSION_A = "NONE", RAM_EXTENSION_B = "NONE", RAM_MODE = "TDP",
  parameter RDADDR_COLLISION_HWCONFIG = "DELAYED_WRITE", RSTREG_PRIORITY_A = "RSTREG", RSTREG_PRIORITY_B = "RSTREG", SIM_COLLISION_CHECK = "ALL", SIM_DEVICE = "7SERIES",
  parameter WRITE_MODE_A = "WRITE_FIRST", WRITE_MODE_B = "WRITE_FIRST",
  parameter [0:0] IS_CLKARDCLK_INVERTED = 0, IS_CLKBWRCLK_INVERTED = 0, IS_ENARDEN_INVERTED = 0, IS_ENBWREN_INVERTED = 0,
  parameter [0:0] IS_RSTRAMARSTRAM_INVERTED = 0, IS_RSTRAMB_INVERTED = 0, IS_RSTREGARSTREG_INVERTED = 0, IS_RSTREGB_INVERTED = 0,
  parameter [35:0] INIT_A = 0, INIT_B = 0, SRVAL_A = 0, SRVAL_B = 0,
  parameter [255:0] INIT_00 = 0
    , INIT_01 = 0, INIT_02 = 0, INIT_03 = 0, INIT_04 = 0, INIT_05 = 0, INIT_06 = 0, INIT_07 = 0, INIT_08 = 0, INIT_09 = 0, INIT_0A = 0, INIT_0B = 0, INIT_0C = 0, INIT_0D = 0, INIT_0E = 0,
    INIT_0F = 0, INIT_10 = 0, INIT_11 = 0, INIT_12 = 0, INIT_13 = 0, INIT_14 = 0, INIT_15 = 0, INIT_16 = 0, INIT_17 = 0, INIT_18 = 0, INIT_19 = 0, INIT_1A = 0, INIT_1B = 0, INIT_1C = 0,
    INIT_1D = 0, INIT_1E = 0, INIT_1F = 0, INIT_20 = 0, INIT_21 = 0, INIT_22 = 0, INIT_23 = 0, INIT_24 = 0, INIT_25 = 0, INIT_26 = 0, INIT_27 = 0, INIT_28 = 0, INIT_29 = 0, INIT_2A = 0,
    INIT_2B = 0, INIT_2C = 0, INIT_2D = 0, INIT_2E = 0, INIT_2F = 0, INIT_30 = 0, INIT_31 = 0, INIT_32 = 0, INIT_33 = 0, INIT_34 = 0, INIT_35 = 0, INIT_36 = 0, INIT_37 = 0, INIT_38 = 0,
    INIT_39 = 0, INIT_3A = 0, INIT_3B = 0, INIT_3C = 0, INIT_3D = 0, INIT_3E = 0, INIT_3F = 0, INIT_40 = 0, INIT_41 = 0, INIT_42 = 0, INIT_43 = 0, INIT_44 = 0, INIT_45 = 0, INIT_46 = 0,
    INIT_47 = 0, INIT_48 = 0, INIT_49 = 0, INIT_4A = 0, INIT_4B = 0, INIT_4C = 0, INIT_4D = 0, INIT_4E = 0, INIT_4F = 0, INIT_50 = 0, INIT_51 = 0, INIT_52 = 0, INIT_53 = 0, INIT_54 = 0,
    INIT_55 = 0, INIT_56 = 0, INIT_57 = 0, INIT_58 = 0, INIT_59 = 0, INIT_5A = 0, INIT_5B = 0, INIT_5C = 0, INIT_5D = 0, INIT_5E = 0, INIT_5F = 0, INIT_60 = 0, INIT_61 = 0, INIT_62 = 0,
    INIT_63 = 0, INIT_64 = 0, INIT_65 = 0, INIT_66 = 0, INIT_67 = 0, INIT_68 = 0, INIT_69 = 0, INIT_6A = 0, INIT_6B = 0, INIT_6C = 0, INIT_6D = 0, INIT_6E = 0, INIT_6F = 0, INIT_70 = 0,
    INIT_71 = 0, INIT_72 = 0, INIT_73 = 0, INIT_74 = 0, INIT_75 = 0, INIT_76 = 0, INIT_77 = 0, INIT_78 = 0, INIT_79 = 0, INIT_7A = 0, INIT_7B = 0, INIT_7C = 0, INIT_7D = 0, INIT_7E = 0,
    INIT_7F = 0,
  parameter [255:0] INITP_00 = 0
    , INITP_01 = 0, INITP_02 = 0, INITP_03 = 0, INITP_04 = 0, INITP_05 = 0, INITP_06 = 0, INITP_07 = 0, INITP_08 = 0, INITP_09 = 0, INITP_0A = 0, INITP_0B = 0, INITP_0C = 0, INITP_0D = 0,
    INITP_0E = 0, INITP_0F = 0
) (
  output CASCADEOUTA, CASCADEOUTB, DBITERR, SBITERR, output [31:0] DOADO, DOBDO, output [3:0] DOPADOP, DOPBDOP, output [7:0] ECCPARITY, output [8:0] RDADDRECC,
  input [15:0] ADDRARDADDR, ADDRBWRADDR, input CASCADEINA, CASCADEINB, CLKARDCLK, CLKBWRCLK, input [31:0] DIADI, DIBDI, input [3:0] DIPADIP, DIPBDIP,
  input ENARDEN, ENBWREN, INJECTDBITERR, INJECTSBITERR, REGCEAREGCE, REGCEB, RSTRAMARSTRAM, RSTRAMB, RSTREGARSTREG, RSTREGB, input [3:0] WEA, input [7:0] WEBWE
);
  localparam SDP = RAM_MODE == "SDP";                                                    // port A reads, port B writes, 72 bits each
  initial if (IS_CLKARDCLK_INVERTED || IS_CLKBWRCLK_INVERTED || EN_ECC_READ != "FALSE" || EN_ECC_WRITE != "FALSE" || RAM_EXTENSION_A != "NONE" || RAM_EXTENSION_B != "NONE" || INIT_FILE != "NONE" ||
    RSTREG_PRIORITY_A != "RSTREG" || RSTREG_PRIORITY_B != "RSTREG" || (SDP && (READ_WIDTH_A != 72 || WRITE_WIDTH_B != 72))) $fatal(1, "%m: a setting that is not modelled");
  wire [71:0] a, b;
  cell_bram #(.A(15), .RA(READ_WIDTH_A), .WA(SDP ? 0 : WRITE_WIDTH_A), .RB(SDP ? 0 : READ_WIDTH_B), .WB(WRITE_WIDTH_B), .QA(DOA_REG), .QB(DOB_REG),
    .OLDA(WRITE_MODE_A == "READ_FIRST"), .OLDB(WRITE_MODE_B == "READ_FIRST"), .KEEPA(WRITE_MODE_A == "NO_CHANGE"), .KEEPB(WRITE_MODE_B == "NO_CHANGE"),
    .IA({INIT_B[35:32], INIT_A[35:32], INIT_B[31:0], INIT_A[31:0]}), .IB({4'd0, INIT_B[35:32], 32'd0, INIT_B[31:0]}),
    .SA({SRVAL_B[35:32], SRVAL_A[35:32], SRVAL_B[31:0], SRVAL_A[31:0]}), .SB({4'd0, SRVAL_B[35:32], 32'd0, SRVAL_B[31:0]}),
    .D(
    {INIT_7F, INIT_7E, INIT_7D, INIT_7C, INIT_7B, INIT_7A, INIT_79, INIT_78, INIT_77, INIT_76, INIT_75, INIT_74, INIT_73, INIT_72, INIT_71, INIT_70, INIT_6F, INIT_6E, INIT_6D, INIT_6C,
    INIT_6B, INIT_6A, INIT_69, INIT_68, INIT_67, INIT_66, INIT_65, INIT_64, INIT_63, INIT_62, INIT_61, INIT_60, INIT_5F, INIT_5E, INIT_5D, INIT_5C, INIT_5B, INIT_5A, INIT_59, INIT_58,
    INIT_57, INIT_56, INIT_55, INIT_54, INIT_53, INIT_52, INIT_51, INIT_50, INIT_4F, INIT_4E, INIT_4D, INIT_4C, INIT_4B, INIT_4A, INIT_49, INIT_48, INIT_47, INIT_46, INIT_45, INIT_44,
    INIT_43, INIT_42, INIT_41, INIT_40, INIT_3F, INIT_3E, INIT_3D, INIT_3C, INIT_3B, INIT_3A, INIT_39, INIT_38, INIT_37, INIT_36, INIT_35, INIT_34, INIT_33, INIT_32, INIT_31, INIT_30,
    INIT_2F, INIT_2E, INIT_2D, INIT_2C, INIT_2B, INIT_2A, INIT_29, INIT_28, INIT_27, INIT_26, INIT_25, INIT_24, INIT_23, INIT_22, INIT_21, INIT_20, INIT_1F, INIT_1E, INIT_1D, INIT_1C,
    INIT_1B, INIT_1A, INIT_19, INIT_18, INIT_17, INIT_16, INIT_15, INIT_14, INIT_13, INIT_12, INIT_11, INIT_10, INIT_0F, INIT_0E, INIT_0D, INIT_0C, INIT_0B, INIT_0A, INIT_09, INIT_08,
    INIT_07, INIT_06, INIT_05, INIT_04, INIT_03, INIT_02, INIT_01, INIT_00}),
    .P(
    {INITP_0F, INITP_0E, INITP_0D, INITP_0C, INITP_0B, INITP_0A, INITP_09, INITP_08, INITP_07, INITP_06, INITP_05, INITP_04, INITP_03, INITP_02, INITP_01, INITP_00})
  ) m (
    .clka(CLKARDCLK), .ena(ENARDEN ^ IS_ENARDEN_INVERTED), .rsta(RSTRAMARSTRAM ^ IS_RSTRAMARSTRAM_INVERTED), .rega(REGCEAREGCE), .clra(RSTREGARSTREG ^ IS_RSTREGARSTREG_INVERTED),
    .aa(ADDRARDADDR[14:0]), .wea({4'd0, WEA}), .dia({4'd0, DIPADIP, 32'd0, DIADI}), .doa(a),
    .clkb(CLKBWRCLK), .enb(ENBWREN ^ IS_ENBWREN_INVERTED), .rstb(RSTRAMB ^ IS_RSTRAMB_INVERTED), .regb(REGCEB), .clrb(RSTREGB ^ IS_RSTREGB_INVERTED),
    .ab(ADDRBWRADDR[14:0]), .web(SDP ? WEBWE : {4'd0, WEBWE[3:0]}), .dib(SDP ? {DIPBDIP, DIPADIP, DIBDI, DIADI} : {4'd0, DIPBDIP, 32'd0, DIBDI}), .dob(b));
  assign {DOPADOP, DOADO} = {a[67:64], a[31:0]};
  assign {DOPBDOP, DOBDO} = SDP ? {a[71:68], a[63:32]} : {b[67:64], b[31:0]};
  assign {CASCADEOUTA, CASCADEOUTB, DBITERR, SBITERR, ECCPARITY, RDADDRECC} = 0;
endmodule

module RAMB18E1 #(
  parameter integer DOA_REG = 0, DOB_REG = 0, READ_WIDTH_A = 0, READ_WIDTH_B = 0, WRITE_WIDTH_A = 0, WRITE_WIDTH_B = 0,
  parameter INIT_FILE = "NONE", RAM_MODE = "TDP", RDADDR_COLLISION_HWCONFIG = "DELAYED_WRITE", RSTREG_PRIORITY_A = "RSTREG", RSTREG_PRIORITY_B = "RSTREG",
  parameter SIM_COLLISION_CHECK = "ALL", SIM_DEVICE = "7SERIES", WRITE_MODE_A = "WRITE_FIRST", WRITE_MODE_B = "WRITE_FIRST",
  parameter [0:0] IS_CLKARDCLK_INVERTED = 0, IS_CLKBWRCLK_INVERTED = 0, IS_ENARDEN_INVERTED = 0, IS_ENBWREN_INVERTED = 0,
  parameter [0:0] IS_RSTRAMARSTRAM_INVERTED = 0, IS_RSTRAMB_INVERTED = 0, IS_RSTREGARSTREG_INVERTED = 0, IS_RSTREGB_INVERTED = 0,
  parameter [17:0] INIT_A = 0, INIT_B = 0, SRVAL_A = 0, SRVAL_B = 0,
  parameter [255:0] INIT_00 = 0
    , INIT_01 = 0, INIT_02 = 0, INIT_03 = 0, INIT_04 = 0, INIT_05 = 0, INIT_06 = 0, INIT_07 = 0, INIT_08 = 0, INIT_09 = 0, INIT_0A = 0, INIT_0B = 0, INIT_0C = 0, INIT_0D = 0, INIT_0E = 0,
    INIT_0F = 0, INIT_10 = 0, INIT_11 = 0, INIT_12 = 0, INIT_13 = 0, INIT_14 = 0, INIT_15 = 0, INIT_16 = 0, INIT_17 = 0, INIT_18 = 0, INIT_19 = 0, INIT_1A = 0, INIT_1B = 0, INIT_1C = 0,
    INIT_1D = 0, INIT_1E = 0, INIT_1F = 0, INIT_20 = 0, INIT_21 = 0, INIT_22 = 0, INIT_23 = 0, INIT_24 = 0, INIT_25 = 0, INIT_26 = 0, INIT_27 = 0, INIT_28 = 0, INIT_29 = 0, INIT_2A = 0,
    INIT_2B = 0, INIT_2C = 0, INIT_2D = 0, INIT_2E = 0, INIT_2F = 0, INIT_30 = 0, INIT_31 = 0, INIT_32 = 0, INIT_33 = 0, INIT_34 = 0, INIT_35 = 0, INIT_36 = 0, INIT_37 = 0, INIT_38 = 0,
    INIT_39 = 0, INIT_3A = 0, INIT_3B = 0, INIT_3C = 0, INIT_3D = 0, INIT_3E = 0, INIT_3F = 0,
  parameter [255:0] INITP_00 = 0, INITP_01 = 0, INITP_02 = 0, INITP_03 = 0, INITP_04 = 0, INITP_05 = 0, INITP_06 = 0, INITP_07 = 0
) (
  output [15:0] DOADO, DOBDO, output [1:0] DOPADOP, DOPBDOP,
  input [13:0] ADDRARDADDR, ADDRBWRADDR, input CLKARDCLK, CLKBWRCLK, input [15:0] DIADI, DIBDI, input [1:0] DIPADIP, DIPBDIP,
  input ENARDEN, ENBWREN, REGCEAREGCE, REGCEB, RSTRAMARSTRAM, RSTRAMB, RSTREGARSTREG, RSTREGB, input [1:0] WEA, input [3:0] WEBWE
);
  localparam SDP = RAM_MODE == "SDP";                                                    // port A reads, port B writes, 36 bits each
  initial if (IS_CLKARDCLK_INVERTED || IS_CLKBWRCLK_INVERTED || INIT_FILE != "NONE" || RSTREG_PRIORITY_A != "RSTREG" || RSTREG_PRIORITY_B != "RSTREG" ||
    (SDP && (READ_WIDTH_A != 36 || WRITE_WIDTH_B != 36))) $fatal(1, "%m: a setting that is not modelled");
  wire [71:0] a, b;
  cell_bram #(.A(14), .RA(READ_WIDTH_A), .WA(SDP ? 0 : WRITE_WIDTH_A), .RB(SDP ? 0 : READ_WIDTH_B), .WB(WRITE_WIDTH_B), .QA(DOA_REG), .QB(DOB_REG),
    .OLDA(WRITE_MODE_A == "READ_FIRST"), .OLDB(WRITE_MODE_B == "READ_FIRST"), .KEEPA(WRITE_MODE_A == "NO_CHANGE"), .KEEPB(WRITE_MODE_B == "NO_CHANGE"),
    .IA({4'd0, INIT_B[17:16], INIT_A[17:16], 32'd0, INIT_B[15:0], INIT_A[15:0]}), .IB({6'd0, INIT_B[17:16], 48'd0, INIT_B[15:0]}),
    .SA({4'd0, SRVAL_B[17:16], SRVAL_A[17:16], 32'd0, SRVAL_B[15:0], SRVAL_A[15:0]}), .SB({6'd0, SRVAL_B[17:16], 48'd0, SRVAL_B[15:0]}),
    .D(
    {INIT_3F, INIT_3E, INIT_3D, INIT_3C, INIT_3B, INIT_3A, INIT_39, INIT_38, INIT_37, INIT_36, INIT_35, INIT_34, INIT_33, INIT_32, INIT_31, INIT_30, INIT_2F, INIT_2E, INIT_2D, INIT_2C,
    INIT_2B, INIT_2A, INIT_29, INIT_28, INIT_27, INIT_26, INIT_25, INIT_24, INIT_23, INIT_22, INIT_21, INIT_20, INIT_1F, INIT_1E, INIT_1D, INIT_1C, INIT_1B, INIT_1A, INIT_19, INIT_18,
    INIT_17, INIT_16, INIT_15, INIT_14, INIT_13, INIT_12, INIT_11, INIT_10, INIT_0F, INIT_0E, INIT_0D, INIT_0C, INIT_0B, INIT_0A, INIT_09, INIT_08, INIT_07, INIT_06, INIT_05, INIT_04,
    INIT_03, INIT_02, INIT_01, INIT_00}),
    .P({INITP_07, INITP_06, INITP_05, INITP_04, INITP_03, INITP_02, INITP_01, INITP_00})
  ) m (
    .clka(CLKARDCLK), .ena(ENARDEN ^ IS_ENARDEN_INVERTED), .rsta(RSTRAMARSTRAM ^ IS_RSTRAMARSTRAM_INVERTED), .rega(REGCEAREGCE), .clra(RSTREGARSTREG ^ IS_RSTREGARSTREG_INVERTED),
    .aa(ADDRARDADDR), .wea({6'd0, WEA}), .dia({6'd0, DIPADIP, 48'd0, DIADI}), .doa(a),
    .clkb(CLKBWRCLK), .enb(ENBWREN ^ IS_ENBWREN_INVERTED), .rstb(RSTRAMB ^ IS_RSTRAMB_INVERTED), .regb(REGCEB), .clrb(RSTREGB ^ IS_RSTREGB_INVERTED),
    .ab(ADDRBWRADDR), .web(SDP ? {4'd0, WEBWE} : {6'd0, WEBWE[1:0]}), .dib(SDP ? {4'd0, DIPBDIP, DIPADIP, 32'd0, DIBDI, DIADI} : {6'd0, DIPBDIP, 48'd0, DIBDI}), .dob(b));
  assign {DOPADOP, DOADO} = {a[65:64], a[15:0]};
  assign {DOPBDOP, DOBDO} = SDP ? {a[67:66], a[31:16]} : {b[65:64], b[15:0]};
endmodule

// ------------------------------------------------------------------------------------------------ arithmetic
module DSP48E1 #(
  parameter integer ACASCREG = 1, ADREG = 1, ALUMODEREG = 1, AREG = 1, BCASCREG = 1, BREG = 1, CARRYINREG = 1, CARRYINSELREG = 1, CREG = 1, DREG = 1, INMODEREG = 1, MREG = 1, OPMODEREG = 1, PREG = 1,
  parameter AUTORESET_PATDET = "NO_RESET", A_INPUT = "DIRECT", B_INPUT = "DIRECT", SEL_MASK = "MASK", SEL_PATTERN = "PATTERN", USE_DPORT = "FALSE", USE_MULT = "MULTIPLY", USE_PATTERN_DETECT = "NO_PATDET", USE_SIMD = "ONE48",
  parameter [47:0] MASK = 0, PATTERN = 0, parameter [3:0] IS_ALUMODE_INVERTED = 0, parameter [0:0] IS_CARRYIN_INVERTED = 0, IS_CLK_INVERTED = 0, parameter [4:0] IS_INMODE_INVERTED = 0, parameter [6:0] IS_OPMODE_INVERTED = 0
) (
  output [29:0] ACOUT, output [17:0] BCOUT, output CARRYCASCOUT, output [3:0] CARRYOUT, output MULTSIGNOUT, OVERFLOW, output [47:0] P, output PATTERNBDETECT, PATTERNDETECT, output [47:0] PCOUT, output UNDERFLOW,
  input [29:0] A, ACIN, input [3:0] ALUMODE, input [17:0] B, BCIN, input [47:0] C, input CARRYCASCIN, CARRYIN, input [2:0] CARRYINSEL,
  input CEA1, CEA2, CEAD, CEALUMODE, CEB1, CEB2, CEC, CECARRYIN, CECTRL, CED, CEINMODE, CEM, CEP, CLK, input [24:0] D, input [4:0] INMODE, input MULTSIGNIN, input [6:0] OPMODE, input [47:0] PCIN,
  input RSTA, RSTALLCARRYIN, RSTALUMODE, RSTB, RSTC, RSTCTRL, RSTD, RSTINMODE, RSTM, RSTP
);
  initial if (IS_CLK_INVERTED || USE_SIMD != "ONE48" || USE_PATTERN_DETECT != "NO_PATDET" || ALUMODEREG != 0 || CARRYINREG != 0 || CARRYINSELREG != 0 || INMODEREG != 0 || OPMODEREG != 0) $fatal(1, "%m: a setting that is not modelled");
  wire [3:0] am = ALUMODE ^ IS_ALUMODE_INVERTED;
  wire [4:0] im = INMODE ^ IS_INMODE_INVERTED;
  wire [6:0] om = OPMODE ^ IS_OPMODE_INVERTED;
  wire       ci = CARRYIN ^ IS_CARRYIN_INVERTED;
  reg [29:0] a1 = 0, a2 = 0;
  reg [17:0] b1 = 0, b2 = 0;
  reg [47:0] cr = 0, pr = 0;
  reg [24:0] dr = 0, ad = 0;
  reg signed [42:0] mr = 0;
  wire [29:0] ain = A_INPUT == "CASCADE" ? ACIN : A;
  wire [17:0] bin = B_INPUT == "CASCADE" ? BCIN : B;
  wire [29:0] qa1 = AREG == 2 ? a1 : ain, qa2 = AREG == 0 ? ain : a2;
  wire [17:0] qb1 = BREG == 2 ? b1 : bin, qb2 = BREG == 0 ? bin : b2;
  wire [47:0] qc = CREG ? cr : C;
  wire [24:0] qd = DREG ? dr : D;
  // pre-adder and multiplier
  wire [24:0] am_a = im[1] ? 25'd0 : qa2[24:0];
  wire [24:0] sum  = (im[2] ? qd : 25'd0) + (im[3] ? ~am_a : am_a) + im[3];
  wire [24:0] qad  = ADREG ? ad : sum;
  wire signed [24:0] ma = USE_DPORT == "TRUE" ? qad : am_a;
  wire signed [17:0] mb = qb2;
  wire signed [42:0] prod = ma * mb;
  wire signed [42:0] qm = USE_MULT == "NONE" ? 43'sd0 : MREG ? mr : prod;
  // the wide adder
  wire       mult = om[3:0] == 4'b0101;
  reg [47:0] x, y, z;
  always @* begin
    case (om[1:0]) 2'd0: x = 48'd0; 2'd1: x = {{5{qm[42]}}, qm}; 2'd2: x = pr; default: x = {qa2, qb2}; endcase
    case (om[3:2]) 2'd0: y = 48'd0; 2'd1: y = 48'd0; 2'd2: y = ~48'd0; default: y = qc; endcase
    case (om[6:4]) 3'd0: z = 48'd0; 3'd1: z = PCIN; 3'd2: z = pr; 3'd3: z = qc; 3'd4: z = pr; 3'd5: z = {{17{PCIN[47]}}, PCIN[47:17]}; 3'd6: z = {{17{pr[47]}}, pr[47:17]}; default: z = 48'd0; endcase
  end
  wire [47:0] xy = x + y + ci;
  reg  [47:0] s;
  always @* case (am) 4'b0000: s = z + xy; 4'b0011: s = z - xy; 4'b0001: s = ~z + xy; 4'b0010: s = ~(z + xy); default: s = 48'd0; endcase
  always @(posedge CLK) begin
    if (RSTA) begin a1 <= 0; a2 <= 0; end else begin if (CEA1) a1 <= ain; if (CEA2) a2 <= qa1; end
    if (RSTB) begin b1 <= 0; b2 <= 0; end else begin if (CEB1) b1 <= bin; if (CEB2) b2 <= qb1; end
    if (RSTC) cr <= 0; else if (CEC) cr <= C;
    if (RSTD) begin dr <= 0; ad <= 0; end else begin if (CED) dr <= D; if (CEAD) ad <= sum; end
    if (RSTM) mr <= 0; else if (CEM) mr <= prod;
    if (RSTP) pr <= 0; else if (CEP) pr <= s;
    if (am[3:2] != 0 || im[0] || im[4] || ((om[1:0] == 2'd2 || om[6:4] == 3'd2 || om[6:4] == 3'd4 || om[6:4] == 3'd6) && PREG == 0) || CARRYINSEL != 0 || (om[0] != om[2] && (om[1:0] == 2'd1 || om[3:2] == 2'd1)) || om[6:4] == 3'd7) $fatal(1, "%m: an operation that is not modelled, OPMODE %b ALUMODE %b", om, am);
  end
  generate if (PREG != 0) begin : g_p assign P = pr; end else begin : g_s assign P = s; end endgenerate
  assign PCOUT = P;
  assign ACOUT = ACASCREG == 0 ? ain : ACASCREG == 1 && AREG == 2 ? a1 : a2;
  assign BCOUT = BCASCREG == 0 ? bin : BCASCREG == 1 && BREG == 2 ? b1 : b2;
  assign {CARRYCASCOUT, CARRYOUT, MULTSIGNOUT, OVERFLOW, PATTERNBDETECT, PATTERNDETECT, UNDERFLOW} = 0;
endmodule

// ------------------------------------------------------------------------------------------------ clock, pins, configuration
// The clock generator passes its input on: the simulation counts clocks, not nanoseconds.
module MMCME2_ADV #(
  parameter BANDWIDTH = "OPTIMIZED", CLKOUT4_CASCADE = "FALSE", COMPENSATION = "ZHOLD", SS_EN = "FALSE", SS_MODE = "CENTER_HIGH", STARTUP_WAIT = "FALSE",
  parameter CLKFBOUT_USE_FINE_PS = "FALSE", CLKOUT0_USE_FINE_PS = "FALSE", CLKOUT1_USE_FINE_PS = "FALSE", CLKOUT2_USE_FINE_PS = "FALSE", CLKOUT3_USE_FINE_PS = "FALSE", CLKOUT4_USE_FINE_PS = "FALSE", CLKOUT5_USE_FINE_PS = "FALSE", CLKOUT6_USE_FINE_PS = "FALSE",
  parameter real CLKFBOUT_MULT_F = 5.0, CLKFBOUT_PHASE = 0.0, CLKIN1_PERIOD = 0.0, CLKIN2_PERIOD = 0.0, CLKOUT0_DIVIDE_F = 1.0, CLKOUT0_DUTY_CYCLE = 0.5, CLKOUT0_PHASE = 0.0, CLKOUT1_DUTY_CYCLE = 0.5, CLKOUT1_PHASE = 0.0,
  parameter real CLKOUT2_DUTY_CYCLE = 0.5, CLKOUT2_PHASE = 0.0, CLKOUT3_DUTY_CYCLE = 0.5, CLKOUT3_PHASE = 0.0, CLKOUT4_DUTY_CYCLE = 0.5, CLKOUT4_PHASE = 0.0, CLKOUT5_DUTY_CYCLE = 0.5, CLKOUT5_PHASE = 0.0, CLKOUT6_DUTY_CYCLE = 0.5, CLKOUT6_PHASE = 0.0,
  parameter real REF_JITTER1 = 0.01, REF_JITTER2 = 0.01, parameter integer CLKOUT1_DIVIDE = 1, CLKOUT2_DIVIDE = 1, CLKOUT3_DIVIDE = 1, CLKOUT4_DIVIDE = 1, CLKOUT5_DIVIDE = 1, CLKOUT6_DIVIDE = 1, DIVCLK_DIVIDE = 1, SS_MOD_PERIOD = 10000,
  parameter [0:0] IS_CLKINSEL_INVERTED = 0, IS_PSEN_INVERTED = 0, IS_PSINCDEC_INVERTED = 0, IS_PWRDWN_INVERTED = 0, IS_RST_INVERTED = 0
) (
  output CLKFBOUT, CLKFBOUTB, CLKFBSTOPPED, CLKINSTOPPED, CLKOUT0, CLKOUT0B, CLKOUT1, CLKOUT1B, CLKOUT2, CLKOUT2B, CLKOUT3, CLKOUT3B, CLKOUT4, CLKOUT5, CLKOUT6, output [15:0] DO, output DRDY, LOCKED, PSDONE,
  input CLKFBIN, CLKIN1, CLKIN2, CLKINSEL, input [6:0] DADDR, input DCLK, DEN, input [15:0] DI, input DWE, PSCLK, PSEN, PSINCDEC, PWRDWN, RST
);
  reg [3:0] n = 0;
  always @(posedge CLKIN1) if (!n[3]) n <= n + 1;
  assign LOCKED = n[3], CLKOUT0 = CLKIN1, CLKFBOUT = CLKIN1;
  assign {CLKFBOUTB, CLKFBSTOPPED, CLKINSTOPPED, CLKOUT0B, CLKOUT1, CLKOUT1B, CLKOUT2, CLKOUT2B, CLKOUT3, CLKOUT3B, CLKOUT4, CLKOUT5, CLKOUT6, DO, DRDY, PSDONE} = 0;
endmodule
module MMCME2_BASE #(parameter real CLKIN1_PERIOD = 10.0, CLKFBOUT_MULT_F = 8.0, CLKOUT0_DIVIDE_F = 10.0, parameter integer DIVCLK_DIVIDE = 1) (
  input CLKIN1, CLKFBIN, PWRDWN, RST, output CLKOUT0, LOCKED, CLKFBOUT, CLKFBOUTB, CLKOUT0B, CLKOUT1, CLKOUT1B, CLKOUT2, CLKOUT2B, CLKOUT3, CLKOUT3B, CLKOUT4, CLKOUT5, CLKOUT6);
  MMCME2_ADV m (.CLKIN1(CLKIN1), .CLKOUT0(CLKOUT0), .LOCKED(LOCKED), .CLKFBOUT(CLKFBOUT));
endmodule
module BUFG  (output O, input I); assign O = I; endmodule
module IBUF  #(parameter CAPACITANCE = "DONT_CARE", IBUF_DELAY_VALUE = "0", IBUF_LOW_PWR = "TRUE", IFD_DELAY_VALUE = "AUTO", IOSTANDARD = "DEFAULT", CCIO_EN = "TRUE") (output O, input I); assign O = I; endmodule
module OBUF  #(parameter CAPACITANCE = "DONT_CARE", IOSTANDARD = "DEFAULT", SLEW = "SLOW", parameter integer DRIVE = 12) (output O, input I); assign O = I; endmodule
module OBUFT #(parameter CAPACITANCE = "DONT_CARE", IOSTANDARD = "DEFAULT", SLEW = "SLOW", parameter integer DRIVE = 12) (output O, input I, T); assign O = T ? 1'bz : I; endmodule
module IOBUF #(parameter IBUF_LOW_PWR = "TRUE", IOSTANDARD = "DEFAULT", SLEW = "SLOW", parameter integer DRIVE = 12) (output O, inout IO, input I, T); assign IO = T ? 1'bz : I; assign O = IO; endmodule
// Like the real cell, the first three clocks after configuration are lost.
module STARTUPE2 #(parameter PROG_USR = "FALSE", parameter real SIM_CCLK_FREQ = 0.0) (
  output CFGCLK, CFGMCLK, EOS, PREQ, input CLK, GSR, GTS, KEYCLEARB, PACK, USRCCLKO, USRCCLKTS, USRDONEO, USRDONETS);
  wire cclk = USRCCLKO;                                                                   // the flash model in sim/clawd_sim.cpp drops them
  assign {CFGCLK, CFGMCLK, PREQ} = 0, EOS = 1;
endmodule
module PULLUP (input O); endmodule                                                        // no effect here: the wires are always driven
