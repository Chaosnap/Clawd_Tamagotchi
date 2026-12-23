// Simple dual-port RAM: one write port, one read port, one clock.
// LAT = 1 or 2 clocks (2 uses the block RAM output register). A read of the
// address being written returns the old word.
`default_nettype none
`include "mem_path.svh"
module ram_sdp #(
  parameter int W     = 16,
  parameter int D     = 1024,
  parameter int LAT   = 2,
  parameter     STYLE = "block",
  parameter     INIT  = ""
) (
  input  logic                 clk,
  input  logic                 we,
  input  logic [$clog2(D)-1:0] waddr,
  input  logic [W-1:0]         wdata,
  input  logic [$clog2(D)-1:0] raddr,
  output logic [W-1:0]         rdata
);
  (* ram_style = STYLE *) logic [W-1:0] mem [0:D-1];
  logic [W-1:0] q;

  generate
    if (INIT != "") begin : g_init
      initial $readmemh({`MEM_PATH, INIT}, mem);
    end else begin : g_zero
      initial for (int i = 0; i < D; i++) mem[i] = '0;
    end
  endgenerate

  always_ff @(posedge clk) begin
    if (we) mem[waddr] <= wdata;
    q <= mem[raddr];
  end

  generate
    if (LAT == 2) begin : g_reg
      always_ff @(posedge clk) rdata <= q;
    end else begin : g_noreg
      assign rdata = q;
    end
  endgenerate
endmodule
`default_nettype wire
