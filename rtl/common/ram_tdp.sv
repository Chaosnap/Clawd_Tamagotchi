// True dual-port block RAM, both ports read and write, one clock, latency 2.
// Each port returns the old word when it writes. If both ports write the same
// address in one clock the result is undefined; users must avoid it.
`default_nettype none
`include "mem_path.svh"
module ram_tdp #(
  parameter int W    = 16,
  parameter int D    = 1024,
  parameter     INIT = ""
) (
  input  logic                 clk,
  input  logic                 a_we,
  input  logic [$clog2(D)-1:0] a_addr,
  input  logic [W-1:0]         a_wdata,
  output logic [W-1:0]         a_rdata,
  input  logic                 b_we,
  input  logic [$clog2(D)-1:0] b_addr,
  input  logic [W-1:0]         b_wdata,
  output logic [W-1:0]         b_rdata
);
  /* verilator lint_off MULTIDRIVEN */  // two write ports are the point of this RAM
  (* ram_style = "block" *) logic [W-1:0] mem [0:D-1];
  /* verilator lint_on MULTIDRIVEN */
  logic [W-1:0] a_q, b_q;

  generate
    if (INIT != "") begin : g_init
      initial $readmemh({`MEM_PATH, INIT}, mem);
    end else begin : g_zero
      initial for (int i = 0; i < D; i++) mem[i] = '0;
    end
  endgenerate

  always @(posedge clk) begin
    if (a_we) mem[a_addr] <= a_wdata;
    a_q <= mem[a_addr];
  end
  always @(posedge clk) begin
    if (b_we) mem[b_addr] <= b_wdata;
    b_q <= mem[b_addr];
  end
  always_ff @(posedge clk) begin
    a_rdata <= a_q;
    b_rdata <= b_q;
  end
endmodule
`default_nettype wire
