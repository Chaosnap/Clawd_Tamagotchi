// Runs one program on claw_core with a simple bus memory and prints its DBG output.
// tb/claw_core_test.py writes the programs and compares with tools/iss.py.
`timescale 1ns / 1ps
module tb_claw_core;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, tick = 0;
  always #5 clk = ~clk;
  logic idle, dbg_valid; logic [31:0] live; logic [4:0] dbg_tid; logic [15:0] dbg_data, bus_rdata; bus_t bus;
  logic [11:0] x_addr, x1; logic [15:0] x_data, x2, spare [0:4095]; initial $readmemh("mem/spare.mem", spare);
  always @(posedge clk) begin x1 <= x_addr; x2 <= spare[x1]; x_data <= x2; end
  claw_core dut (.clk, .rst, .tick, .idle, .live, .rng(32'h0), .bus, .bus_rdata, .x_addr, .x_data, .dbg_valid, .dbg_tid, .dbg_data);
  logic [15:0] mem [0:65535]; logic [15:0] q [1:3];
  initial foreach (mem[i]) mem[i] = 0;
  always @(posedge clk) begin
    if (bus.we) mem[bus.addr] <= bus.wdata;
    q[1] <= bus.re ? mem[bus.addr] : 16'h0; q[2] <= q[1]; q[3] <= q[2]; bus_rdata <= q[3];
    if (bus.we && bus.re) $display("FAIL read and write in one clock");
    if (dbg_valid) $display("DBG %0d %0d", dbg_tid, dbg_data);
  end
  int ticks = 0, cyc = 0, g;
  always @(posedge clk) cyc++;
  initial begin
    void'($value$plusargs("ticks=%d", ticks));
    repeat (5) @(posedge clk); @(negedge clk) rst = 0;
    for (int t = 0; t <= ticks; t++) begin
      repeat (100) @(negedge clk); g = 0;
      while (!idle && g < 20000000) begin @(negedge clk); g++; end
      if (g >= 20000000) begin $display("FAIL runs without end"); $finish; end
      if (t < ticks) begin while (dut.slot != 5'd31) @(negedge clk); tick = 1; @(negedge clk) tick = 0; end     // `now` changes just before slot 0
    end
    $display("LIVE %h", live); $display("END %0d", cyc);
    $finish;
  end
endmodule
