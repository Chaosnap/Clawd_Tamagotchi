// Picture memory, built from banks of 4096 words (the last one may be smaller), latency 3 on both ports.
// Port A: 8 pixels of 4 bits for the compositor.
// A block RAM is 36 bits wide and pictures need 32 of them. The 4 bits that are left over, those of all banks at the
// same address put side by side, are a constant memory for the scripts (LDC 0x6000..0x6FFF) with a port of its own:
// 16 bits per word below address 2048; above it, where the last bank has ended, bits 15..12 are 0.
// Bank n is initialised from <INIT>_b<n>.mem: 9 hex digits, the first one is the spare digit.
`include "mem_path.svh"
module compositor_gfx #(
  parameter int KWORDS = 14,       // size in units of 1024 words, 14 to 16
  parameter     INIT   = "gfx"
) (
  input  logic        clk,
  input  logic [13:0] addr,
  output logic [31:0] data,
  input  logic [11:0] x_addr,
  output logic [15:0] x_data
);
  localparam int BANKS = 4;
  logic [13:0] addr1;
  logic [11:0] x_addr1;
  logic [1:0]  sel2;
  logic        high2;
  logic [35:0] a_q [0:BANKS-1];
  logic [35:0] b_q [0:BANKS-1];

  // A write enable that never comes, see rom_banked
  (* dont_touch = "true" *) logic never;
  initial never = 1'b0;
  always @(posedge clk) never <= 1'b0;

  always_ff @(posedge clk) begin
    addr1   <= addr;
    x_addr1 <= x_addr;
    sel2    <= addr1[13:12];
    high2   <= x_addr1[11];
  end

  generate
    for (genvar g = 0; g < BANKS; g++) begin : g_bank
      localparam logic [7:0] DIGIT = 8'h30 + 8'(g);
      localparam int DEPTH = (g == BANKS - 1) ? KWORDS * 1024 - g * 4096 : 4096;
      localparam int DW    = $clog2(DEPTH);
      (* ram_style = "block" *) logic [35:0] mem [0:DEPTH-1];
      initial $readmemh({`MEM_PATH, INIT, "_b", DIGIT, ".mem"}, mem);
      always_ff @(posedge clk) begin
        if (never) mem[addr1[DW-1:0]] <= '0;
        a_q[g] <= mem[addr1[DW-1:0]];
      end
      always_ff @(posedge clk) b_q[g] <= mem[x_addr1[DW-1:0]];
    end
  endgenerate

  always_ff @(posedge clk) begin
    data   <= a_q[sel2][31:0];
    x_data <= {high2 ? 4'h0 : b_q[3][35:32], b_q[2][35:32], b_q[1][35:32], b_q[0][35:32]};
  end

  wire unused_g = &{1'b0, a_q[0][35:32], a_q[1][35:32], a_q[2][35:32], a_q[3][35:32], b_q[0][31:0], b_q[1][31:0], b_q[2][31:0], b_q[3][31:0]};
endmodule
