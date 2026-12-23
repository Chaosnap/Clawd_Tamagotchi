// The conductor with modelled engines of random speed: phase order, mutual exclusion,
// late ticks, slow terminals, missing terminal, threads that never sleep, counters.
`timescale 1ns / 1ps
module tb_sys_ctrl;
  import clawd_pkg::*;
  import regs_pkg::*;
  logic clk = 0, rst = 1;
  always #5 clk = ~clk;
  int errors = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask

  bus_t bus = '0; logic [15:0] rdata;
  logic tick = 0, ms = 0;
  logic ent_start, ent_busy = 0, cpu_tick, cpu_idle = 1, eng_start, part_busy = 0, life_busy = 0, ca_busy = 0, pal_busy = 0, freeze;
  logic [31:0] cpu_live = 32'h0000_00FF;
  logic [15:0] tick_cnt;
  logic comp_start, comp_busy = 0, scan_start, scan_busy = 0, direct, cmd_redraw, cmd_resync, cmd_detach;
  logic present = 0, connect = 0, tx_fire = 0, frame_done = 0, idle;
  logic [13:0] dirty_cells = 14'd77;
  sys_ctrl dut (.clk, .rst, .bus, .rdata, .tick, .ms, .ent_start, .ent_busy, .cpu_tick, .cpu_idle, .cpu_live, .eng_start,
    .part_busy, .life_busy, .ca_busy, .pal_busy, .freeze, .tick_cnt, .comp_start, .comp_busy, .scan_start, .scan_busy, .direct,
    .cmd_redraw, .cmd_resync, .cmd_detach, .present, .connect, .kbd_ext(1'b1), .cols(9'd160), .rows(8'd50), .baud(16'd20000),
    .tx_fire, .frame_done, .dirty_cells, .rng(32'h12345678), .settled, .idle);

  // Engines: busy from the clock after the pulse for a random time
  int t_ent = 0, t_cpu = 0, t_part = 0, t_life = 0, t_ca = 0, t_pal = 0, t_comp = 0, t_scan = 0;
  int lim = 300, scan_lim = 500;
  bit rush = 0;                                  // ticks come faster than the work: threads go on in the background
  logic settled;
  bit hog = 0;                                   // a thread that never sleeps
  int n_ent = 0, n_cpu = 0, n_comp = 0, n_scan = 0;
  bit saw_detach = 0;
  always @(posedge clk) if (cmd_detach) saw_detach = 1;
  always @(posedge clk) begin
    if (ent_start) begin t_ent = 1 + $urandom_range(lim); n_ent++; if (t_cpu > 0 && !hog && !rush) bad("entities move while threads run"); if (t_comp > 0) bad("entities move while painting"); if (t_part + t_life + t_ca + t_pal > 0) bad("engines still busy at the next tick"); end
    if (cpu_tick) begin t_cpu = $urandom_range(lim); n_cpu++; if (t_ent > 0) bad("threads woken while entities move"); if (!eng_start) bad("engines not started with the threads"); end
    if (eng_start) begin t_part = 1 + $urandom_range(lim); t_life = 1 + $urandom_range(lim); t_ca = 1 + $urandom_range(lim); t_pal = 1 + $urandom_range(lim); end
    if (comp_start) begin t_comp = 1 + $urandom_range(lim); n_comp++; if ((t_cpu > 0 && !hog && !rush) || t_ent + t_part + t_life + t_ca + t_pal > 0) bad("painting an unfinished world"); if (t_scan > 0) bad("painting while the last frame is being sent"); if (!present) bad("painting without a terminal"); end
    if (scan_start) begin t_scan = 1 + $urandom_range(scan_lim); n_scan++; if (t_comp > 0) bad("scan before the picture is finished"); end
    if (rst) begin t_ent = 0; t_cpu = 0; t_part = 0; t_life = 0; t_ca = 0; t_pal = 0; t_comp = 0; t_scan = 0; end
    frame_done <= t_scan == 1;
    ent_busy <= t_ent > 0; part_busy <= t_part > 0; life_busy <= t_life > 0; ca_busy <= t_ca > 0; pal_busy <= t_pal > 0;
    comp_busy <= t_comp > 0; scan_busy <= t_scan > 0; cpu_idle <= !hog && t_cpu == 0;
    if (t_ent > 0) t_ent--; if (t_cpu > 0) t_cpu--; if (t_part > 0) t_part--; if (t_life > 0) t_life--;
    if (t_ca > 0) t_ca--; if (t_pal > 0) t_pal--; if (t_comp > 0) t_comp--; if (t_scan > 0) t_scan--;
  end

  task automatic pulse_tick(); @(negedge clk) tick = 1; @(negedge clk) tick = 0; endtask
  task automatic rd(input logic [15:0] a, output logic [15:0] v);
    @(negedge clk) bus = '{we: 0, re: 1, addr: a, wdata: 0};
    @(negedge clk) bus = '0;
    @(negedge clk); @(negedge clk) v = rdata;
    @(negedge clk) if (rdata !== 0) bad("rdata stays on the bus");
  endtask
  task automatic wrt(input logic [15:0] a, input logic [15:0] v);
    @(negedge clk) bus = '{we: 1, re: 0, addr: a, wdata: v};
    @(negedge clk) bus = '0;
  endtask
  task automatic until_idle(); int g; g = 0; while (!idle && g < 50000) begin @(posedge clk); g++; end if (g >= 50000) bad("never idle"); endtask

  logic [15:0] v, v2;
  int c0, s0;
  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0;
    // no terminal: ticks run, nothing is painted
    repeat (50) begin pulse_tick(); repeat (3) @(posedge clk); until_idle(); end
    if (n_ent != 50 || n_cpu != 50 || n_comp != 0) bad($sformatf("without terminal: %0d ticks, %0d frames", n_ent, n_comp));
    // terminal present: one frame per tick when everything is fast enough
    present = 1;
    repeat (200) begin pulse_tick(); repeat (3) @(posedge clk); until_idle(); end
    // the first frame shows the world as it was when the terminal appeared
    if (n_ent != 250 || n_comp != 201 || n_scan != 201) bad($sformatf("with terminal: %0d ticks, %0d frames, %0d scans", n_ent, n_comp, n_scan));
    // slow terminal: ticks go on during a long scan and no tick is lost
    scan_lim = 30000; c0 = n_comp;
    repeat (300) begin pulse_tick(); repeat (2500) @(posedge clk); end
    until_idle();
    if (n_ent != 550) bad($sformatf("slow terminal lost ticks: %0d", n_ent));
    if (n_comp - c0 < 20 || n_comp - c0 > 120) bad($sformatf("slow terminal: %0d frames for 300 ticks", n_comp - c0));
    // ticks that come faster than the work: one is remembered, overruns are counted
    scan_lim = 100; until_idle(); rd(A_SYS_OVERRUN, v); rush = 1;
    repeat (100) begin pulse_tick(); repeat (150) @(posedge clk); end
    until_idle(); rush = 0; rd(A_SYS_OVERRUN, v2);
    if (v2 <= v) bad("overruns not counted");
    // a thread that never sleeps must not stop the world
    hog = 1; s0 = n_ent; c0 = n_comp;
    repeat (50) begin pulse_tick(); repeat (3000) @(posedge clk); end
    if (n_ent - s0 < 49) bad($sformatf("a busy thread stopped the world: %0d ticks", n_ent - s0));
    if (n_comp - c0 < 45) bad($sformatf("a busy thread froze the picture: %0d frames for 50 ticks", n_comp - c0));
    hog = 0; until_idle();
    // registers and commands
    rd(A_SYS_THREADS, v); if (v != 8) bad("thread count");
    rd(A_SYS_CFG_PART, v); if (v != 512) bad("particle count");
    rd(A_SYS_TICK, v); if (v != 16'(n_ent)) bad("tick counter");
    rd(A_SYS_FRAME, v); if (v != 16'(n_scan)) bad($sformatf("frame counter %0d, %0d", v, n_scan));
    rd(A_SYS_DIRTY, v); if (v != 77) bad("dirty counter");
    rd(16'h1430, v); if (v != 0) bad("answers for registers of the entity engine");
    wrt(A_SYS_CTRL, 16'h0006); if (!freeze || !direct) bad("control bits");
    c0 = n_comp; repeat (5) begin pulse_tick(); repeat (3) @(posedge clk); until_idle(); end
    if (n_comp != c0) bad("painting although RENDER_EN is 0");
    wrt(A_SYS_CTRL, 16'h0001);
    wrt(A_SYS_CMD, 16'h0008); repeat (5) @(posedge clk); if (!saw_detach) bad("detach command lost");
    connect = 1; @(negedge clk) connect = 0; rd(A_SYS_TERM, v); if (v != 16'h7) bad("connection flag");
    wrt(A_SYS_CMD, 16'h0004); rd(A_SYS_TERM, v); if (v != 16'h3) bad("connection flag not cleared");
    // minutes since reset
    @(negedge clk) rst = 1; @(negedge clk) rst = 0;
    repeat (59999) begin @(negedge clk) ms = 1; @(negedge clk) ms = 0; end
    rd(A_SYS_UPTIME, v); if (v != 0) bad("the first minute is too short");
    @(negedge clk) ms = 1; @(negedge clk) ms = 0; rd(A_SYS_UPTIME, v); if (v != 1) bad("no minute after 60 000 ms");
    repeat (120000) begin @(negedge clk) ms = 1; @(negedge clk) ms = 0; end
    rd(A_SYS_UPTIME, v); if (v != 3) bad($sformatf("%0d minutes instead of 3", v));
    if (errors == 0) $display("PASS %0d ticks, %0d frames, phase order never violated", n_ent, n_comp);
    $finish;
  end
endmodule
