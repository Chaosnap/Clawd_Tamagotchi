// Drives term_engine from a command file (tb/term_engine_test.py) and prints the bytes it sends.
// The palette and the back buffer are models with the timing of the real ones.
`timescale 1ns / 1ps
module tb_term_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata;
  logic start = 0, busy, redraw = 0, resync = 0, detach = 0, heartbeat = 0, present = 0, direct = 0, pal_ack, pal_dirty, pal_diff, tx_valid, tx_ready = 1, tx_low = 1, frame_done;
  logic signed [8:0] scroll_dx = 0; logic signed [6:0] scroll_dy = 0;
  logic [8:0] cols = 160; logic [7:0] rows = 50, pal_addr, tx_data; logic [12:0] bb_addr; logic [15:0] bb_data, bb_q; logic [23:0] pal_rgb; logic [13:0] dirty_cells;
  term_engine dut (.*);

  logic [15:0] bb [0:8191]; logic [23:0] cur [0:255], sent [0:255], cq, sq; int slot = 0;
  function automatic logic far(input logic [7:0] a, input logic [7:0] b); far = a > b ? a - b > 1 : b - a > 1; endfunction
  initial for (int i = 0; i < 256; i++) begin cur[i] = 0; sent[i] = 0; end
  always @(posedge clk) begin
    bb_q <= bb[bb_addr]; bb_data <= bb_q; cq <= cur[pal_addr]; sq <= sent[pal_addr];
    pal_rgb <= sq; pal_diff <= cq != sq; pal_dirty <= far(cq[23:16], sq[23:16]) || far(cq[15:8], sq[15:8]) || far(cq[7:0], sq[7:0]);
    if (pal_ack) sent[pal_addr] <= cur[pal_addr];
  end

  // the wire
  string line = ""; int n_done = 0, slow = 0, ev = 0, ev_wait = 0;
  always @(posedge clk) begin
    if (tx_valid && tx_ready) line = {line, $sformatf("%02x", tx_data)};
    if (frame_done) n_done++;
    tx_ready <= slow == 0 || $urandom_range(slow) == 0;
    {redraw, resync, detach, heartbeat} <= '0;
    if (ev_wait == 1) begin                            // something happens in the middle of a frame
      if (ev == 0) redraw <= 1; if (ev == 1) resync <= 1; if (ev == 2) begin detach <= 1; present <= 0; end if (ev == 3) heartbeat <= 1;
    end
    if (ev_wait > 0) ev_wait <= ev_wait - 1;
  end
  int clocks;
  task automatic settle(input int most); int q = 0; clocks = 0;
    while (q < 40) begin @(negedge clk); clocks++; q = busy || tx_valid || ev_wait > 0 ? 0 : q + 1; if (clocks > most) begin $display("FAIL hangs in state %0d", dut.state); $finish; end end
  endtask
  task automatic print(); $display("T %0d %0d %0d %s", n_done, dirty_cells, clocks - 40, line); line = ""; n_done = 0; endtask
  task automatic run_start();
    @(negedge clk); start = 1; @(negedge clk); start = 0;
    if (!busy) $display("FAIL busy does not rise"); settle(20_000_000); print();
  endtask
  // 10 cell {address, pixels}; 11 choose colour, 12 its value; 13 .. 18 inputs; 20 event now; 21 speed of the wire; 22 event after a while {clocks, event}
  task automatic custom(input int n, input int v);
    case (n)
      10: bb[v >> 16] = v[15:0];
      11: slot = v;
      12: cur[slot] = v[23:0];
      13: scroll_dx = v[8:0];
      14: scroll_dy = v[6:0];
      15: cols = v[8:0];
      16: rows = v[7:0];
      17: direct = v[0];
      18: present = v[0];
      20: begin @(negedge clk); ev = v; ev_wait = 1; repeat (3) @(negedge clk); settle(2_000_000); print(); end
      21: slow = v;
      22: begin @(negedge clk); ev = v & 15; ev_wait = v >> 4; end
      default: ;
    endcase
  endtask
  `include "bus_script.svh"
  initial begin
    repeat (5) @(negedge clk); rst = 0; run_file(); $display("END"); $finish;
  end
endmodule
