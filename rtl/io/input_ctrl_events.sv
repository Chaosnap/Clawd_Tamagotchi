// Event dispatcher: collects events from many independent sources, at most one is
// queued per clock, into a 16-entry FIFO that scripts read.
// Source 0 (keys) is queued at once; the others wait as pending flags, and their
// code inputs must stay valid until the next event of the same source.
`default_nettype none
module input_ctrl_events #(
  parameter int N = 8
) (
  input  logic               clk,
  input  logic               rst,
  input  logic [N-1:0]       set,
  input  logic [N-1:0][15:0] code,
  input  logic               pop,
  output logic [15:0]        head    // oldest event, 0 = none
);
  logic [N-1:1] pend;
  logic [4:0]   wp, rp;
  logic         full, push;
  logic [15:0]  din, q;
  logic [N-1:1] take;

  always_comb begin
    take = '0;
    din  = code[0];
    push = set[0];
    if (!set[0])
      for (int i = N - 1; i > 0; i--)
        if (pend[i]) begin
          take    = '0;
          take[i] = 1'b1;
          din     = code[i];
          push    = 1'b1;
        end
  end

  assign full = wp == {~rp[4], rp[3:0]};
  assign head = wp == rp ? 16'h0000 : q;
  lutram #(.W(16), .D(16)) u_fifo (.clk, .we(push && !full), .waddr(wp[3:0]), .wdata(din), .raddr(rp[3:0]), .rdata(q));

  always_ff @(posedge clk) begin
    pend <= (pend & ~take) | set[N-1:1];
    if (push && !full) wp <= wp + 1'b1;
    if (pop && wp != rp) rp <= rp + 1'b1;
    if (rst) begin
      pend <= '0;
      wp   <= '0;
      rp   <= '0;
    end
  end
endmodule
`default_nettype wire
