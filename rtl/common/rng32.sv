// 32-bit xorshift generator, a new word every clock. `stir` mixes in outside
// events (key strokes, buttons) so that two power-ups do not stay identical.
`default_nettype none
module rng32 #(
  parameter logic [31:0] SEED = 32'h1BADC0DE
) (
  input  logic        clk,
  input  logic        rst,
  input  logic        stir,
  output logic [31:0] q
);
  logic [31:0] a, b, c;
  assign a = q ^ (q << 13);
  assign b = a ^ (a >> 17);
  assign c = b ^ (b << 5);
  always_ff @(posedge clk) begin
    if (rst) q <= SEED;
    else if (!(stir && c == 32'h1)) q <= stir ? c ^ 32'h1 : c;  // never reaches 0
  end
endmodule
`default_nettype wire
