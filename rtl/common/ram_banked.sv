// Large RAM built from banks of 4096 words (the last one may be smaller): port A reads and writes, port B reads.
// Latency 3 on both ports: address register, block RAM, bank select register.
// Bank n is initialised from <INIT>_b<n>.mem. Addresses beyond the fitted banks read 0.
`default_nettype none
`include "mem_path.svh"
module ram_banked #(
  parameter int W     = 16,
  parameter int KWORDS = 12,       // size in units of 1024 words
  parameter int AW    = 14,
  parameter     INIT  = ""
) (
  input  logic          clk,
  input  logic          a_we,
  input  logic [AW-1:0] a_addr,
  input  logic [W-1:0]  a_wdata,
  output logic [W-1:0]  a_rdata,
  input  logic [AW-1:0] b_addr,
  output logic [W-1:0]  b_rdata
);
  localparam int BW    = AW - 12;
  localparam int BANKS = (KWORDS + 3) / 4;
  logic          a_we1;
  logic [AW-1:0] a_addr1, b_addr1;
  logic [W-1:0]  a_wdata1;
  logic [BW-1:0] a_sel2, b_sel2;
  logic [W-1:0]  a_q [0:BANKS-1];
  logic [W-1:0]  b_q [0:BANKS-1];

  always_ff @(posedge clk) begin
    a_we1    <= a_we;
    a_addr1  <= a_addr;
    a_wdata1 <= a_wdata;
    b_addr1  <= b_addr;
    a_sel2   <= a_addr1[AW-1:12];
    b_sel2   <= b_addr1[AW-1:12];
  end

  generate
    for (genvar g = 0; g < BANKS; g++) begin : g_bank
      localparam logic [7:0] DIGIT = 8'h30 + 8'(g);
      localparam int DEPTH = (g == BANKS - 1) ? KWORDS * 1024 - g * 4096 : 4096;
      localparam int DW    = $clog2(DEPTH);
      (* ram_style = "block" *) logic [W-1:0] mem [0:DEPTH-1];
      if (INIT != "") begin : g_init
        initial $readmemh({`MEM_PATH, INIT, "_b", DIGIT, ".mem"}, mem);
      end else begin : g_zero
        initial for (int i = 0; i < DEPTH; i++) mem[i] = '0;
      end
      always_ff @(posedge clk) begin
        if (a_we1 && a_addr1[AW-1:12] == BW'(g)) mem[a_addr1[DW-1:0]] <= a_wdata1;
        a_q[g] <= mem[a_addr1[DW-1:0]];
      end
      always_ff @(posedge clk) b_q[g] <= mem[b_addr1[DW-1:0]];
    end
  endgenerate

  always_ff @(posedge clk) begin
    a_rdata <= '0;
    b_rdata <= '0;
    for (int i = 0; i < BANKS; i++) begin
      if (a_sel2 == BW'(i)) a_rdata <= a_q[i];
      if (b_sel2 == BW'(i)) b_rdata <= b_q[i];
    end
  end
endmodule
`default_nettype wire
