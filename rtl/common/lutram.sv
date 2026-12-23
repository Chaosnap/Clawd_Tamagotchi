// Distributed RAM: synchronous write, combinational read.
`default_nettype none
`include "mem_path.svh"
module lutram #(
  parameter int W    = 8,
  parameter int D    = 32,
  parameter     INIT = ""
) (
  input  logic                 clk,
  input  logic                 we,
  input  logic [$clog2(D)-1:0] waddr,
  input  logic [W-1:0]         wdata,
  input  logic [$clog2(D)-1:0] raddr,
  output logic [W-1:0]         rdata
);
  (* ram_style = "distributed" *) logic [W-1:0] mem [0:D-1];

  generate
    if (INIT != "") begin : g_init
      initial $readmemh({`MEM_PATH, INIT}, mem);
    end else begin : g_zero
      initial for (int i = 0; i < D; i++) mem[i] = '0;
    end
  endgenerate

  always_ff @(posedge clk) if (we) mem[waddr] <= wdata;
  assign rdata = mem[raddr];
endmodule
`default_nettype wire
