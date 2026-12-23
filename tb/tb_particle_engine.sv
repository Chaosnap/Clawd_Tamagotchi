// Drives particle_engine from a command file (tb/particle_engine_test.py).
`timescale 1ns / 1ps
module tb_particle_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, start = 0, freeze = 0, busy, draw = 0, draw_busy; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata, r0, r1; assign rdata = r0 | r1; view_t view = '0; plot_t plot;
  logic [31:0] fixed = 0, live_rng, rng; logic free = 0;
  rng32 u_rng (.clk, .rst, .stir(1'b0), .q(live_rng)); assign rng = free ? live_rng : fixed;
  logic d_req, o_req; logic [13:0] d_wa, o_wa; logic [3:0] d_mid;
  logic [NCLI-1:0] gnt, rv; logic [15:0] rd; mapdesc_t [NCLI-1:0] mt;
  particle_engine dut (.clk, .rst, .bus, .rdata(r0), .start, .freeze, .busy, .view, .rng, .wm_req(d_req), .wm_addr(d_wa), .wm_gnt(gnt[2]), .wm_rvalid(rv[2]), .wm_rd(rd),
    .mt_id(d_mid), .mt(mt[2]), .draw, .draw_busy, .plot);
  world_mem #(.WORLD_K(4)) u_w (.clk, .rst, .bus, .rdata(r1), .req({1'b0, d_req, 1'b0, o_req}), .addr({14'b0, d_wa, 14'b0, o_wa}), .gnt, .rvalid(rv), .rd, .mt_id({4'b0, d_mid, 8'b0}), .mt);
  always @(posedge clk) begin o_req <= $urandom_range(3) == 0; o_wa <= 14'($urandom); end
  int worst = 0;
  task automatic settle(); int n = 0;
    while (busy) begin @(negedge clk); n++; if (n > 60000) begin $display("FAIL hangs"); $finish; end end
    if (n > worst) worst = n;
  endtask
  task automatic run_start(); @(negedge clk); start = 1; @(negedge clk); start = 0; settle(); endtask
  // 0 wait; 1 fixed random word (high half), 2 (low half); 3 camera x, 4 camera y, 5 map; 6 print the pool; 7 draw; 8 real random numbers on/off
  task automatic custom(input int n, input int v); int g = 0;
    case (n)
      0: begin repeat (3) @(negedge clk); settle(); end
      1: fixed[31:16] = 16'(v); 2: fixed[15:0] = 16'(v);
      3: view.cam_x = 12'(v); 4: view.cam_y = 12'(v); 5: view.map = 4'(v);
      6: for (int i = 0; i < 512; i++) $display("Q %015x", dut.u_pool.mem[i]);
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
    repeat (5) @(negedge clk); rst = 0; repeat (3) @(negedge clk); settle(); worst = 0; run_file(); $display("CLOCKS %0d", worst); $display("END"); $finish;
  end
endmodule
