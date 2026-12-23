// Drives palette_engine from a command file (tb/palette_engine_test.py).
`timescale 1ns / 1ps
module tb_palette_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, start = 0, busy; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata; logic [7:0] pal_addr = 0; logic [23:0] pal_rgb; logic pal_dirty, pal_diff, pal_ack = 0;
  palette_engine dut (.*);
  task automatic settle(); int n = 0;
    while (busy) begin @(negedge clk); n++; if (n > 20000) begin $display("FAIL hangs"); $finish; end end
  endtask
  task automatic run_start();
    @(negedge clk); start = 1; @(negedge clk); start = 0; repeat (3) @(negedge clk); settle(); repeat (3) @(negedge clk); settle();
  endtask
  // 0: wait; 1: print all 256 entries as "P index sent dirty diff"; 2: acknowledge entry v
  task automatic custom(input int n, input int v);
    if (n == 0) begin repeat (3) @(negedge clk); settle(); repeat (3) @(negedge clk); settle(); end
    if (n == 1) for (int i = 0; i < 258; i++) begin
      if (i > 1) $display("P %0d %06x %b %b", i - 2, pal_rgb, pal_dirty, pal_diff);
      if (i < 256) pal_addr = 8'(i);
      @(negedge clk);
    end
    if (n == 2) begin pal_addr = 8'(v); @(negedge clk); pal_ack = 1; @(negedge clk); pal_ack = 0; end
  endtask
  `include "bus_script.svh"
  initial begin
    repeat (5) @(negedge clk); rst = 0; run_file(); $display("END"); $finish;
  end
endmodule
