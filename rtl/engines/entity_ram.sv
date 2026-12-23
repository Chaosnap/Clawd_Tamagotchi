// Entity table: 64 entities x 16 words. Port A: script bus. Port B: entity
// engine and compositor (they never run at the same time).
`default_nettype none
module entity_ram
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic [9:0]  b_addr,
  input  logic        b_we,
  input  logic [15:0] b_wdata,
  output logic [15:0] b_rdata       // 2 clocks after b_addr
);
  logic        hit, re1, re2;
  logic [15:0] q;

  assign hit = bus.addr[15:10] == B_ENT[15:10];

  ram_tdp #(.W(16), .D(1024)) u_ram (
    .clk, .a_we(bus.we && hit), .a_addr(bus.addr[9:0]), .a_wdata(bus.wdata), .a_rdata(q),
    .b_we, .b_addr, .b_wdata, .b_rdata);

  always_ff @(posedge clk) begin
    re1   <= bus.re && hit && !rst;
    re2   <= re1;
    rdata <= re2 ? q : 16'h0;
  end
endmodule
`default_nettype wire
