// Synchronous FIFO with first-word fall-through. D must be a power of two.
// `count` includes the word waiting at the output. Writes to a full FIFO and
// reads from an empty one are ignored.
`default_nettype none
module fifo_sync #(
  parameter int W     = 8,
  parameter int D     = 2048,
  parameter     STYLE = "block"
) (
  input  logic                 clk,
  input  logic                 rst,
  input  logic                 wr,
  input  logic [W-1:0]         wdata,
  output logic                 full,
  input  logic                 rd,
  output logic [W-1:0]         rdata,
  output logic                 empty,
  output logic [$clog2(D):0]   count
);
  localparam int AW = $clog2(D);
  (* ram_style = STYLE *) logic [W-1:0] mem [0:D-1];
  logic [AW-1:0] wp, rp;
  logic [AW:0]   stored;       // words in the memory array
  logic [W-1:0]  mem_q;
  logic          q_valid;      // mem_q holds a word that was taken from the array
  logic          out_valid;
  logic          do_wr, do_rd, fetch, move;

  assign full  = count[AW];
  assign empty = !out_valid;
  assign do_wr = wr && !full;
  assign do_rd = rd && out_valid;
  assign move  = q_valid && (!out_valid || do_rd);    // mem_q -> output register
  assign fetch = (stored != 0) && (!q_valid || move); // array -> mem_q

  always_ff @(posedge clk) begin
    if (do_wr) mem[wp] <= wdata;
    if (fetch) mem_q <= mem[rp];
  end

  always_ff @(posedge clk) begin
    if (move) rdata <= mem_q;
    if (rst) begin
      wp        <= '0;
      rp        <= '0;
      stored    <= '0;
      count     <= '0;
      q_valid   <= 1'b0;
      out_valid <= 1'b0;
    end else begin
      if (do_wr) wp <= wp + 1'b1;
      if (fetch) rp <= rp + 1'b1;
      stored    <= stored + (AW+1)'(do_wr) - (AW+1)'(fetch);
      count     <= count + (AW+1)'(do_wr) - (AW+1)'(do_rd);
      q_valid   <= fetch || (q_valid && !move);
      out_valid <= move || (out_valid && !do_rd);
    end
  end
endmodule
`default_nettype wire
