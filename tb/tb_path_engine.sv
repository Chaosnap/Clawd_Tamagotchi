// Drives path_engine from a command file (tb/path_engine_test.py).
`timescale 1ns / 1ps
module tb_path_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata, r0, r1; assign rdata = r0 | r1;
  logic d_req, o_req; logic [13:0] d_wa, o_wa; logic [3:0] d_mid; logic [NCLI-1:0] gnt, rv; logic [15:0] rd; mapdesc_t [NCLI-1:0] mt;
  path_engine dut (.clk, .rst, .bus, .rdata(r0), .wm_req(d_req), .wm_addr(d_wa), .wm_gnt(gnt[3]), .wm_rvalid(rv[3]), .wm_rd(rd), .mt_id(d_mid), .mt(mt[3]));
  world_mem #(.WORLD_K(12)) u_w (.clk, .rst, .bus, .rdata(r1), .req({d_req, 2'b0, o_req}), .addr({d_wa, 28'b0, o_wa}), .gnt, .rvalid(rv), .rd, .mt_id({d_mid, 12'b0}), .mt);
  always @(posedge clk) begin o_req <= $urandom_range(3) == 0; o_wa <= 14'($urandom); end
  int worst = 0;
  task automatic run_start(); @(negedge clk); endtask
  // 1 wait until every field is done; 2 wait v clocks
  task automatic custom(input int n, input int v); int g = 0;
    if (n == 2) repeat (v) @(negedge clk);
    else begin
      while (|dut.pend || |dut.work) begin @(negedge clk); g++; if (g > 90000) begin $display("FAIL hangs"); $finish; end end
      if (v == 1 && g > worst) worst = g;
    end
  endtask
  `include "bus_script.svh"
  initial begin
    repeat (5) @(negedge clk); rst = 0; run_file(); $display("CLOCKS %0d", worst); $display("END"); $finish;
  end
endmodule
