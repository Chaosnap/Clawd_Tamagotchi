// Drives entity_engine with entity RAM and tile RAM from a command file (tb/entity_engine_test.py).
`timescale 1ns / 1ps
module tb_entity_engine;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, start = 0, freeze = 0, busy; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata, r0, r1, r2; assign rdata = r0 | r1 | r2;
  logic [9:0] ea; logic ew; logic [15:0] ewd, erd;
  logic [NCLI-1:0] req, gnt, rv; logic [NCLI-1:0][13:0] wa; logic [15:0] rd; logic [NCLI-1:0][3:0] mid; mapdesc_t [NCLI-1:0] mt;
  entity_engine dut (.clk, .rst, .bus, .rdata(r0), .start, .freeze, .busy, .ent_addr(ea), .ent_we(ew), .ent_wdata(ewd), .ent_rdata(erd),
    .wm_req(d_req), .wm_addr(d_wa), .wm_gnt(gnt[1]), .wm_rvalid(rv[1]), .wm_rd(rd), .mt_id(d_mid), .mt(mt[1]));
  entity_ram u_er (.clk, .rst, .bus, .rdata(r1), .b_addr(ea), .b_we(ew && busy), .b_wdata(ewd), .b_rdata(erd));
  world_mem #(.WORLD_K(4)) u_w (.clk, .rst, .bus, .rdata(r2), .req, .addr(wa), .gnt, .rvalid(rv), .rd, .mt_id(mid), .mt);
  logic o_req, d_req; logic [13:0] o_wa, d_wa; logic [3:0] d_mid;
  assign req = {2'b0, d_req, o_req}; assign wa = {28'b0, d_wa, o_wa}; assign mid = {8'b0, d_mid, 4'b0};
  always @(posedge clk) begin o_req <= $urandom_range(3) == 0; o_wa <= 14'($urandom); end      // another reader gets in the way
  int worst = 0;
  task automatic run_start(); int n = 0;
    @(negedge clk); start = 1; @(negedge clk); start = 0;
    while (busy) begin @(negedge clk); n++; if (n > 100000) begin $display("FAIL hangs"); $finish; end end
    if (n > worst) worst = n;
  endtask
  task automatic custom(input int n, input int v); freeze = v[0]; endtask
  `include "bus_script.svh"
  initial begin
    repeat (5) @(negedge clk); rst = 0; run_file(); $display("CLOCKS %0d", worst); $display("END"); $finish;
  end
endmodule
