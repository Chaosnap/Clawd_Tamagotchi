// Drives life_engine from a command file (tb/life_engine_test.py).
`timescale 1ns / 1ps
module tb_life_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, start = 0, freeze = 0, busy, draw = 0, draw_busy; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata, tick_cnt = 0; view_t view = '0; plot_t plot; logic [31:0] fixed = 0, live_rng, rng; logic free = 0;
  rng32 u_rng (.clk, .rst, .stir(1'b0), .q(live_rng)); assign rng = free ? live_rng : fixed;
  life_engine dut (.*);
  int worst = 0;
  task automatic run_start(); int n = 0;
    @(negedge clk); start = 1; @(negedge clk); start = 0;
    while (busy) begin @(negedge clk); n++; if (n > 60000) begin $display("FAIL hangs"); $finish; end end
    if (n > worst) worst = n;
  endtask
  // 1 fixed random word (high half), 2 (low half); 3 tick; 5 map shown; 6 print the pool; 7 draw; 8 real random numbers on/off
  task automatic custom(input int n, input int v); int g = 0;
    case (n)
      1: fixed[31:16] = 16'(v); 2: fixed[15:0] = 16'(v); 3: tick_cnt = 16'(v); 5: view.map = 4'(v);
      6: for (int i = 0; i < 384; i++) $display("Q %018x", dut.u_pool.mem[i][71:64] == 0 ? 72'd0 : dut.u_pool.mem[i]);
      7: begin
        @(negedge clk); draw = 1; @(negedge clk); draw = 0;
        if (!draw_busy) $display("FAIL draw_busy is late");
        while (draw_busy) begin if (plot.valid) $display("D %0d %0d %0d", plot.x, plot.y, plot.color); @(negedge clk); g++; if (g > 60000) begin $display("FAIL draw hangs"); $finish; end end
        if (plot.valid) $display("FAIL plot after draw_busy"); $display("D end");
      end
      default: free = v[0];
    endcase
  endtask
  `include "bus_script.svh"
  initial begin
    repeat (5) @(negedge clk); rst = 0; run_file(); $display("CLOCKS %0d", worst); $display("END"); $finish;
  end
endmodule
