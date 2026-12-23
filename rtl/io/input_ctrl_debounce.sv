// Debouncer for the board's buttons and switches: a synchroniser, then a new level
// must be seen in five 1 ms samples in a row before it counts.
`default_nettype none
module input_ctrl_debounce #(
  parameter int N = 8
) (
  input  logic         clk,
  input  logic         rst,
  input  logic         ms,
  input  logic [N-1:0] raw,
  output logic [N-1:0] level,
  output logic [N-1:0] changed      // one-clock pulse together with the new level
);
  (* ASYNC_REG = "TRUE" *) logic [N-1:0] meta, sync;
  logic [2:0] cnt [0:N-1];
  logic [3:0] warm;                 // the first 8 ms after reset take the levels over silently

  always_ff @(posedge clk) begin
    meta    <= raw;
    sync    <= meta;
    changed <= '0;
    if (ms) begin
      if (!warm[3]) begin
        warm  <= warm + 1'b1;
        level <= sync;
      end else
        for (int i = 0; i < N; i++)
          if (sync[i] == level[i]) cnt[i] <= '0;
          else if (cnt[i] == 3'd4) begin
            cnt[i]     <= '0;
            level[i]   <= sync[i];
            changed[i] <= 1'b1;
          end else cnt[i] <= cnt[i] + 1'b1;
    end
    if (rst) begin
      warm  <= '0;
      level <= '0;
      for (int i = 0; i < N; i++) cnt[i] <= '0;
    end
  end
endmodule
`default_nettype wire
