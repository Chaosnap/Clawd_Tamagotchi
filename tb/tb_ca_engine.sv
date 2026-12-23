// Drives ca_engine from a command file (tb/ca_engine_test.py).
`timescale 1ns / 1ps
module tb_ca_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, start = 0, freeze = 0, busy, draw = 0, draw_busy; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata, tick_cnt = 0; plot_t plot; logic [31:0] fixed = 0, live_rng, rng; logic free = 0;
  rng32 u_rng (.clk, .rst, .stir(1'b0), .q(live_rng)); assign rng = free ? live_rng : fixed;
  ca_engine dut (.*);
  int worst = 0;
  function automatic logic [3:0] cell_at(input int x, input int y);
    logic [11:0] a; a = 12'((y / 2) * 80 + x / 2);
    case ({y[0], x[0]}) 0: return dut.g_bank[0].u_ram.mem[a]; 1: return dut.g_bank[1].u_ram.mem[a]; 2: return dut.g_bank[2].u_ram.mem[a]; default: return dut.g_bank[3].u_ram.mem[a]; endcase
  endfunction
  task automatic run_start(); int n = 0;
    @(negedge clk); start = 1; @(negedge clk); start = 0;
    while (busy) begin @(negedge clk); n++; if (n > 90000) begin $display("FAIL hangs"); $finish; end end
    if (n > worst) worst = n;
  endtask
  // 1 fixed random word (high half), 2 (low half); 3 tick; 5 commands done; 6 print the grid; 7 draw; 8 real random numbers on/off; 9 a random grid
  task automatic custom(input int n, input int v); int g = 0;
    case (n)
      1: fixed[31:16] = 16'(v); 2: fixed[15:0] = 16'(v); 3: tick_cnt = 16'(v);
      5: begin while (!dut.cmd_none || dut.cmd_act) begin @(negedge clk); g++; if (g > 90000) begin $display("FAIL commands hang"); $finish; end end repeat (3) @(negedge clk); end
      6: for (int y = 0; y < 96; y++) begin $write("G "); for (int x = 0; x < 160; x++) $write("%x", cell_at(x, y)); $write("\n"); end
      7: begin
        @(negedge clk); draw = 1; @(negedge clk); draw = 0;
        if (!draw_busy) $display("FAIL draw_busy is late");
        while (draw_busy) begin if (plot.valid) $display("D %0d %0d %0d", plot.x, plot.y, plot.color); @(negedge clk); g++; if (g > 90000) begin $display("FAIL draw hangs"); $finish; end end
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
