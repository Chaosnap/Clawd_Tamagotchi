// Input controller: debouncing, gestures, key holding, events in order, one-tick flags.
`timescale 1ns / 1ps
module tb_input_ctrl;
  import clawd_pkg::*;
  import regs_pkg::*;
  logic clk = 0, rst = 1;
  always #5 clk = ~clk;
  int errors = 0, checks = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask
  bus_t bus = '0; logic [15:0] rdata; logic tick = 0, ms = 0; logic [3:0] btn = 0, sw = 4'b0110;
  key_t key = '0; mouse_t mouse = '0; logic present = 0;
  input_ctrl dut (.clk, .rst, .bus, .rdata, .tick, .ms, .btn_raw(btn), .sw_raw(sw), .key, .mouse, .kbd_ext(1'b1), .present);
  int c = 0;
  always @(posedge clk) begin c <= c + 1; ms <= c % 20 == 0; end            // 1 ms = 20 clocks here
  task automatic wait_ms(input int n); repeat (n * 20) @(posedge clk); endtask
  task automatic do_tick(); @(negedge clk) tick = 1; @(negedge clk) tick = 0; repeat (3) @(posedge clk); endtask
  task automatic wr(input logic [15:0] a, input logic [15:0] v);
    @(negedge clk) bus = '{we: 1, re: 0, addr: a, wdata: v}; @(negedge clk) bus = '0;
  endtask
  task automatic rd(input logic [15:0] a, output logic [15:0] v);
    @(negedge clk) bus = '{we: 0, re: 1, addr: a, wdata: 0}; @(negedge clk) bus = '0;
    @(negedge clk); @(negedge clk) v = rdata; @(negedge clk) if (rdata !== 0) bad("rdata not released");
  endtask
  task automatic expect_reg(input logic [15:0] a, input logic [15:0] want, input string what);
    logic [15:0] v; rd(a, v); checks++; if (v !== want) bad($sformatf("%s = %h, expected %h", what, v, want));
  endtask
  task automatic evt(input int typ, input int code); expect_reg(A_INP_EVT, 16'(typ << 12 | code), "event"); endtask
  task automatic noevt(); expect_reg(A_INP_EVT, 0, "event queue"); endtask
  // down, up, repeat, special, code
  task automatic k(input bit d, input bit u, input bit r, input bit s, input int code);
    @(negedge clk) key = '{valid: 1, down: d, rep: r, up: u, special: s, code: 8'(code)}; @(negedge clk) key = '0; repeat (4) @(posedge clk);
  endtask
  task automatic bounce(input int b, input bit v);
    for (int i = 0; i < 7; i++) begin btn[b] = i[0] ^ v; repeat (13) @(posedge clk); end
    btn[b] = v; wait_ms(8);
  endtask
  task automatic m(input bit d, input bit u, input int b, input int x, input int y, input bit wu = 0, input bit wd = 0);
    @(negedge clk) mouse = '{valid: 1, down: d, up: u, wheel_up: wu, wheel_dn: wd, button: 2'(b), x: 8'(x), y: 7'(y)}; @(negedge clk) mouse = '0;
  endtask

  logic [15:0] v; int n;
  string s = "wasdWASD zj\rxk\t";
  int bitsof [15] = '{4, 1, 8, 2, 4, 1, 8, 2, 16, 16, 16, 16, 32, 32, 64};
  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0; wait_ms(12);
    expect_reg(A_INP_SW, 16'h06, "switches after reset"); noevt();                       // taken over silently
    expect_reg(A_INP_BTNMAP, 16'h0154, "BTNMAP"); expect_reg(A_INP_KEYHOLD, 5, "KEYHOLD");
    // terminal comes: event; pad follows keys
    present = 1; repeat (4) @(posedge clk); evt(EV_CONN, 1); noevt();
    for (int i = 0; i < 15; i++) begin
      k(1, 0, 0, 0, int'(s[i])); evt(EV_KEY, (s[i] >= "A" && s[i] <= "Z") ? int'(s[i]) + 32 : int'(s[i]));
      do_tick(); expect_reg(A_INP_PAD, 16'(bitsof[i]), "PAD"); expect_reg(A_INP_PADP, 16'(bitsof[i]), "PADP"); expect_reg(A_INP_PADR, 0, "PADR");
      k(1, 0, 1, 0, int'(s[i])); noevt();                                                 // repeats give no event
      repeat (70) do_tick(); expect_reg(A_INP_PAD, 16'(bitsof[i]), "PAD while held"); expect_reg(A_INP_PADP, 0, "PADP only once");
      k(0, 1, 0, 0, int'(s[i])); do_tick(); expect_reg(A_INP_PAD, 0, "PAD after release"); expect_reg(A_INP_PADR, 16'(bitsof[i]), "PADR");
      do_tick(); expect_reg(A_INP_PADR, 0, "PADR only once");
    end
    for (int i = 1; i <= 4; i++) begin k(1, 0, 0, 1, i); evt(EV_KEY, 256 + i); end
    do_tick(); expect_reg(A_INP_PAD, 15, "four arrows"); k(0, 1, 0, 1, 0); do_tick(); expect_reg(A_INP_PAD, 0, "focus lost");
    // press without release information lets go after KEYHOLD ticks; a tap inside a tick is seen
    wr(A_INP_KEYHOLD, 9); k(1, 1, 0, 0, "d"); evt(EV_KEY, "d"); n = 0; do_tick(); rd(A_INP_PAD, v);
    while (v[1]) begin n++; do_tick(); rd(A_INP_PAD, v); end
    if (n != 9) bad($sformatf("held for %0d ticks, expected 9", n));
    k(1, 0, 0, 0, "z"); k(0, 1, 0, 0, "z"); do_tick(); expect_reg(A_INP_PAD, 16, "PAD after a tap"); expect_reg(A_INP_PADP, 16, "PADP after a tap"); expect_reg(A_INP_PADR, 16, "PADR after a tap");
    do_tick(); expect_reg(A_INP_PAD, 0, "PAD after a tap is over"); evt(EV_KEY, "z"); noevt();
    // buttons: bounce free, mapped to the pad, short press event
    for (int b = 0; b < 4; b++) begin
      bounce(b, 1); do_tick(); expect_reg(A_INP_BTN, 16'(1 << b), "BTN"); expect_reg(A_INP_PAD, 16'(1 << (16'h0154 >> (4 * b) & 15)), "button on the pad"); noevt();
      bounce(b, 0); do_tick(); expect_reg(A_INP_BTN, 0, "BTN"); evt(EV_BTN, b); noevt(); wait_ms(320);
    end
    wr(A_INP_BTNMAP, 16'hF75F); bounce(0, 1); do_tick(); expect_reg(A_INP_PAD, 0, "unmapped button"); bounce(1, 1); do_tick(); expect_reg(A_INP_PAD, 32, "remapped button");
    bounce(0, 0); bounce(1, 0); evt(EV_BTN, 0); evt(EV_BTN, 1); noevt(); wait_ms(320);
    // double press
    bounce(2, 1); bounce(2, 0); evt(EV_BTN, 2); wait_ms(100); bounce(2, 1); evt(EV_DOUBLE, 2); bounce(2, 0); noevt();
    wait_ms(50); bounce(2, 1); bounce(2, 0); evt(EV_BTN, 2); wait_ms(330); bounce(2, 1); bounce(2, 0); evt(EV_BTN, 2); noevt(); wait_ms(330);
    bounce(2, 1); bounce(2, 0); evt(EV_BTN, 2); bounce(3, 1); bounce(3, 0); evt(EV_BTN, 3); bounce(2, 1); bounce(2, 0); evt(EV_BTN, 2); noevt(); wait_ms(330);
    // long press, combination
    bounce(1, 1); wait_ms(700); noevt(); wait_ms(120); evt(EV_LONG, 1); expect_reg(A_INP_BTN, 16'h22, "long flag"); wait_ms(1000); noevt(); bounce(1, 0); noevt(); expect_reg(A_INP_BTN, 0, "long flag off");
    wait_ms(330); bounce(0, 1); wait_ms(300); bounce(3, 1); wait_ms(700); noevt(); wait_ms(150); evt(EV_COMBO, 9); expect_reg(A_INP_BTN, 16'h99, "combo flag"); bounce(0, 0); wait_ms(1000); bounce(3, 0); noevt(); wait_ms(330);
    // switches
    sw = 4'b0011; wait_ms(8); do_tick(); evt(EV_SWITCH, 8'h01); evt(EV_SWITCH, 8'h20); noevt(); expect_reg(A_INP_SW, 16'h53, "SW with change flags"); do_tick(); expect_reg(A_INP_SW, 16'h03, "SW");
    sw = 4'b0010; repeat (40) @(posedge clk); sw = 4'b0011; wait_ms(10); do_tick(); expect_reg(A_INP_SW, 16'h03, "glitch on a switch"); noevt();
    // mouse
    m(0, 0, 3, 17, 33); do_tick(); expect_reg(A_INP_MX, 17, "MX"); expect_reg(A_INP_MY, 33, "MY"); expect_reg(A_INP_MB, 16'h100, "moved"); do_tick(); expect_reg(A_INP_MB, 0, "moved only once");
    m(1, 0, 0, 18, 33); evt(EV_CLICK, 0); m(1, 0, 2, 18, 33); evt(EV_CLICK, 2); do_tick(); expect_reg(A_INP_MB, 16'h105, "buttons");
    m(0, 0, 0, 18, 34, 1); m(0, 0, 1, 18, 34, 0, 1); do_tick(); expect_reg(A_INP_MB, 16'h705, "wheel"); m(0, 1, 0, 18, 34); do_tick(); expect_reg(A_INP_MB, 16'h004, "one released"); noevt();
    // queue: 16 entries, later ones are dropped, order kept, back-to-back reads
    for (int i = 0; i < 20; i++) begin @(negedge clk) key = '{valid: 1, down: 1, rep: 0, up: 1, special: 0, code: 8'(65 + i)}; end
    @(negedge clk) key = '0; repeat (4) @(posedge clk);
    fork
      for (int i = 0; i < 18; i++) @(negedge clk) bus = '{we: 0, re: 1, addr: A_INP_EVT, wdata: 0};
      begin repeat (4) @(negedge clk); for (int i = 0; i < 17; i++) begin checks++; if (rdata !== (i < 16 ? 16'h1061 + 16'(i) : 16'h0)) bad($sformatf("burst event %0d: %h", i, rdata)); @(negedge clk); end end
    join
    @(negedge clk) bus = '0;
    // terminal lost
    k(1, 0, 0, 0, "a"); m(1, 0, 0, 5, 5); evt(EV_KEY, "a"); evt(EV_CLICK, 0); present = 0; repeat (4) @(posedge clk); do_tick(); expect_reg(A_INP_MB, 16'h100, "mouse after the terminal is gone"); do_tick(); evt(EV_CONN, 0); expect_reg(A_INP_PAD, 0, "pad after the terminal is gone"); noevt();
    if (errors == 0) $display("PASS %0d checks", checks);
    $finish;
  end
endmodule
