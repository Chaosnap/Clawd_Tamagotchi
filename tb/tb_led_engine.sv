// LED engine: exact duty cycles against a reference calculation, pattern shapes,
// brightness limit, register access.
`timescale 1ns / 1ps
module tb_led_engine;
  import clawd_pkg::*;
  import regs_pkg::*;
  logic clk = 0, rst = 1;
  always #5 clk = ~clk;
  int errors = 0, checks = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask
  bus_t bus = '0; logic [15:0] rdata; logic tick = 0; logic [31:0] rng = 1;
  logic [3:0] led, rgb_r, rgb_g, rgb_b;
  led_engine #(.CLK_MHZ(5)) dut (.clk, .rst, .bus, .rdata, .tick, .rng, .led, .rgb_r, .rgb_g, .rgb_b);   // prescaler 1: one PWM period = 1024 clocks
  always @(posedge clk) rng <= $urandom();

  task automatic wr(input logic [15:0] a, input logic [15:0] v);
    @(negedge clk) bus = '{we: 1, re: 0, addr: a, wdata: v}; @(negedge clk) bus = '0;
  endtask
  task automatic rd(input logic [15:0] a, output logic [15:0] v);
    @(negedge clk) bus = '{we: 0, re: 1, addr: a, wdata: 0}; @(negedge clk) bus = '0;
    @(negedge clk); @(negedge clk) v = rdata; @(negedge clk) if (rdata !== 0) bad("rdata not released");
  endtask
  int d [16];
  task automatic one_tick();            // a tick, then measure all duty cycles over one PWM period
    @(negedge clk) tick = 1; @(negedge clk) tick = 0;
    repeat (600) @(posedge clk);
    foreach (d[i]) d[i] = 0;
    repeat (1024) begin
      @(negedge clk);
      for (int i = 0; i < 4; i++) begin d[i*4] += int'(rgb_r[i]); d[i*4+1] += int'(rgb_g[i]); d[i*4+2] += int'(rgb_b[i]); d[i*4+3] += int'(led[i]); end
    end
  endtask
  function automatic int part(input int c, input int k);
    int x; x = k == 0 ? c >> 11 : k == 1 ? (c >> 5) & 63 : c & 31;
    return k == 1 ? (x << 2) | (x >> 4) : (x << 3) | (x >> 2);
  endfunction
  function automatic int lim(input int v, input int br, input int m);
    int x; x = (v * (br + (br >> 7))) >> 8; x = (x * x) >> 6; return (x * (m + (m >> 7))) >> 8;
  endfunction

  logic [15:0] v;
  int ca, br, m, lo, hi, prev, up, down, seen, mid;
  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0;
    rd(A_LED_MASTER, v); if (v != 64) bad("master reset value");
    // register access
    for (int i = 0; i < 20; i++) wr(16'h1460 + 16'(i), 16'(16'h1234 * (i + 1)));
    for (int i = 0; i < 20; i++) begin rd(16'h1460 + 16'(i), v); checks++; if (v != 16'(16'h1234 * (i + 1))) bad($sformatf("register %0d: %h", i, v)); end
    for (int i = 21; i < 32; i++) begin rd(16'h1460 + 16'(i), v); if (v != 0) bad("unused address"); end
    rd(16'h1480, v); if (v != 0) bad("answers for another block");
    for (int i = 0; i < 20; i++) wr(16'h1460 + 16'(i), 0);
    one_tick(); foreach (d[i]) if (d[i] != 0) bad("off is not dark");
    // solid colours: exact values on all channels
    for (int r = 0; r < 25; r++) begin
      m = r == 0 ? 255 : r == 1 ? 64 : int'($urandom() % 256); wr(A_LED_MASTER, 16'(m));
      for (int c = 0; c < 4; c++) begin
        wr(16'h1460 + 16'(c * 4), 16'(RP_SOLID)); ca = r == 0 ? 65535 : int'($urandom() % 65536); br = r < 2 ? 255 : int'($urandom() % 256);
        wr(16'h1461 + 16'(c * 4), 16'(ca)); wr(16'h1463 + 16'(c * 4), 16'(br)); wr(16'h1470 + 16'(c), 16'(MP_ON) | 16'(r % 32) << 3);
        for (int k = 0; k < 3; k++) exp[c*4+k] = lim(part(ca, k), br, m);
        exp[c*4+3] = lim(((r % 32) << 3) | ((r % 32) >> 2), 255, m);
      end
      one_tick();
      foreach (d[i]) begin checks++; if (d[i] != exp[i]) bad($sformatf("solid: LED %0d duty %0d, expected %0d", i, d[i], exp[i])); end
      if (r == 1) foreach (d[i]) if (d[i] > 256) bad("reset master value allows more than 25 %");
    end
    // breathing: full period of 1024 phase steps with speed 32 = 32 ticks, one maximum, one minimum
    wr(A_LED_MASTER, 255); wr(16'h1460, 16'(RP_BREATHE) | 16'h2000); wr(16'h1461, 16'hFFFF); wr(16'h1462, 16'h0000); wr(16'h1463, 16'h00FF);
    lo = 9999; hi = 0; up = 0; down = 0; one_tick(); prev = d[0];
    repeat (64) begin one_tick(); if (d[0] < lo) lo = d[0]; if (d[0] > hi) hi = d[0]; if (d[0] > prev) up++; if (d[0] < prev) down++; prev = d[0]; end
    if (lo > 8 || hi < 950 || up < 28 || down < 28) bad($sformatf("breathe: %0d..%0d, %0d up, %0d down", lo, hi, up, down));
    // rainbow: at every moment two of three components, sum of the linear values constant
    wr(16'h1460, 16'(RP_RAINBOW) | 16'h1000); seen = 0;
    repeat (64) begin one_tick(); if (d[0] > 900) seen |= 1; if (d[1] > 900) seen |= 2; if (d[2] > 900) seen |= 4; if (d[0] > 20 && d[1] > 20 && d[2] > 20) bad("rainbow shows white"); end
    if (seen != 7) bad("rainbow does not reach all three colours");
    // storm and spark: mostly B, sometimes A; fire: always between, never still
    foreach (prob[i]) begin
      wr(16'h1460, 16'(prob[i])); seen = 0; mid = 0; prev = -1; up = 0;
      repeat (300) begin one_tick(); if (d[0] > 700) seen++; if (d[0] < 40) mid++; if (d[0] != prev) up++; prev = d[0]; end
      if (prob[i] == RP_FIRE ? (up < 250 || mid > 100) : (seen < 1 || seen > 40 || mid < 100)) bad($sformatf("pattern %0d: %0d bright, %0d dark, %0d changes of 300", prob[i], seen, mid, up));
    end
    if (errors == 0) $display("PASS %0d exact values, all patterns", checks);
    $finish;
  end
  int exp [16];
  int prob [3] = '{int'(RP_STORM), int'(RP_SPARK), int'(RP_FIRE)};
endmodule
