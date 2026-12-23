// Terminal input: every sequence kitty and plain terminals send, sessions, garbage.
`timescale 1ns / 1ps
module tb_term_input;
  import clawd_pkg::*;
  logic clk = 0, rst = 1;
  always #5 clk = ~clk;
  int errors = 0, checks = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 25) $display("FAIL %s at %0t", what, $time);
  endtask
  logic ms = 0, rx_valid = 0, cmd_detach = 0; logic [7:0] rx_data = 0;
  key_t key; mouse_t mouse; logic present, connect, detach, heartbeat, kbd_ext; logic [8:0] cols; logic [7:0] rows;
  term_input dut (.*);
  int c = 0, msdiv = 40, gap = 3;
  always @(posedge clk) begin c <= c + 1; ms <= c % msdiv == 0; end
  key_t kq [$]; mouse_t mq [$]; int n_con = 0, n_det = 0, n_beat = 0;
  always @(negedge clk) if (!rst) begin
    if (key.valid) kq.push_back(key); if (mouse.valid) mq.push_back(mouse);
    if (connect) n_con++; if (detach) n_det++; if (heartbeat) n_beat++;
    if (connect && !present) bad("connect without a terminal");
  end
  task automatic send(input string s);
    for (int i = 0; i < s.len(); i++) begin
      @(negedge clk) rx_valid = 1; rx_data = s[i] == "~" ? 8'h1B : s[i];         // ~ stands for ESC
      if (gap > 0) begin @(negedge clk) rx_valid = 0; repeat (gap - 1) @(negedge clk); end
    end
    @(negedge clk) rx_valid = 0; repeat (8) @(negedge clk);
  endtask
  task automatic byt(input int b); @(negedge clk) rx_valid = 1; rx_data = 8'(b); @(negedge clk) rx_valid = 0; repeat (8) @(negedge clk); endtask
  task automatic wait_ms(input int n); repeat (n * msdiv) @(negedge clk); endtask
  // expected: event name P press, T press without release, R repeat, U release
  task automatic want(input string ev, input bit special, input int code);
    key_t k; checks++;
    if (kq.size() == 0) begin bad($sformatf("no key event, expected %s %0d", ev, code)); return; end
    k = kq.pop_front();
    if (k.special != special || int'(k.code) != code || k.down != (ev != "U") || k.rep != (ev == "R") || k.up != (ev == "U" || ev == "T"))
      bad($sformatf("key %p, expected %s %0d", k, ev, code));
  endtask
  task automatic quiet_now(input string what); checks++; if (kq.size() != 0 || mq.size() != 0) bad($sformatf("%s: %0d keys, %0d mouse events too many", what, kq.size(), mq.size())); kq = {}; mq = {}; endtask
  task automatic wantm(input bit d, input bit u, input bit wu, input bit wd, input int b, input int x, input int y);
    mouse_t m; checks++;
    if (mq.size() == 0) begin bad("no mouse event"); return; end
    m = mq.pop_front();
    if (m.down != d || m.up != u || m.wheel_up != wu || m.wheel_dn != wd || (b >= 0 && int'(m.button) != b) || int'(m.x) != x || int'(m.y) != y) bad($sformatf("mouse %p, expected d%0d u%0d b%0d %0d,%0d", m, d, u, b, x, y));
  endtask
  task automatic state(input bit p, input int con, input int det, input string what);
    checks++; if (present != p || n_con != con || n_det != det) bad($sformatf("%s: present %0d, %0d connects, %0d detaches", what, present, n_con, n_det)); n_con = 0; n_det = 0;
  endtask

  int b0; string noise = "~[;:0123456789<?u";
  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0;
    // heartbeats look for a terminal; its size reply connects at once
    wait_ms(2500); if (n_beat != 2) bad($sformatf("%0d heartbeats before a terminal", n_beat)); state(0, 0, 0, "nobody there");
    send("~[8;50;160t"); state(1, 1, 0, "size reply"); if (cols != 160 || rows != 50) bad("size");
    send("~[0n~[?62;c~[12;4R~[?1;2$y"); quiet_now("replies"); state(1, 0, 0, "replies");
    for (int pass = 0; pass < 2; pass++) begin
      gap = pass == 0 ? 3 : 0;                                                       // second round: one byte per clock
      send("aZ 5"); want("T", 0, "a"); want("T", 0, "Z"); want("T", 0, " "); want("T", 0, "5");
      byt(13); byt(10); byt(9); byt(8); byt(127); want("T", 0, 13); want("T", 0, 13); want("T", 0, 9); want("T", 0, 127); want("T", 0, 127);
      byt(8'hC3); byt(8'hA9); byt(0); byt(1); quiet_now("bytes without meaning");
      if (pass == 0) begin
        send("~[A~[B~[C~[D~OA~OB~OC~OD"); for (int j = 0; j < 2; j++) for (int i = 1; i <= 4; i++) want("T", 1, i);
        send("~[97u"); want("T", 0, "a"); if (kbd_ext) bad("kbd_ext too early");
        send("~[?11u"); if (!kbd_ext) bad("keyboard flags reply"); quiet_now("flags reply");
      end
      send("~[97u~[97;1:2u~[97;1:3u"); want("P", 0, "a"); want("R", 0, "a"); want("U", 0, "a");
      send("~[A~[1;1:2A~[1;1:3A~[1;2D~[1;1:3D"); want("P", 1, 1); want("R", 1, 1); want("U", 1, 1); want("P", 1, 4); want("U", 1, 4);
      send("~[13u~[27u~[127u~[9u~[32u"); want("P", 0, 13); want("P", 0, 27); want("P", 0, 127); want("P", 0, 9); want("P", 0, " ");
      send("~[120:88;2u~[120:88;2:3u"); want("P", 0, "x"); want("U", 0, "x");         // with alternate key
      send("~[97;65u~[97;129u~[97;1;97u"); want("P", 0, "a"); want("P", 0, "a"); want("P", 0, "a");   // caps lock, num lock, text field
      send("~[57441u~[57444;9u~[57444;1:3u~[128u~[0u~[353u"); quiet_now("modifier keys and unknown keys");
      send("~[100u~[57442;5u~[100;5:3u~[57442;1:3u"); want("P", 0, "d"); want("U", 0, "d");   // release while Ctrl is down
      send("~[100;5u~[100;3u~[100;9u~[1;5A"); quiet_now("shortcuts are not game keys");
      send("~[3~[5;5~[200~"); byt(8'h1B); wait_ms(60); kq = {};                       // unfinished sequences, then recover
      send("~[O"); want("U", 1, 0); send("~[I"); quiet_now("focus in");
      send("~P1+r5463=31~\\~]52;c;QUJD~\\~_Gi=1;OK~\\"); quiet_now("text replies"); send("~]11;rgb:00/00/00"); byt(7); quiet_now("text reply with BEL"); send("k"); want("T", 0, "k");
      // mouse
      send("~[<0;1;1M~[<0;1;1m~[<2;160;48M~[<32;80;20M~[<35;81;21M~[<64;5;5M~[<65;5;5M~[<35;200;60M~[<128;5;5M~[<0;0;4M");
      wantm(1, 0, 0, 0, 0, 0, 0); wantm(0, 1, 0, 0, 0, 0, 0); wantm(1, 0, 0, 0, 2, 159, 94); wantm(0, 0, 0, 0, -1, 79, 38); wantm(0, 0, 0, 0, 3, 80, 40);
      wantm(0, 0, 1, 0, -1, 4, 8); wantm(0, 0, 0, 1, -1, 4, 8); wantm(0, 0, 0, 0, 3, 159, 94); quiet_now("mouse");
    end
    gap = 3; state(1, 0, 0, "after keys");
    // lone escape, double escape, escape in front of a sequence
    byt(8'h1B); wait_ms(30); quiet_now("escape decided too early"); wait_ms(30); want("T", 0, 27); send("~~"); want("T", 0, 27); wait_ms(60); want("T", 0, 27); send("~~[97u"); want("T", 0, 27); want("P", 0, "a");
    send("~["); wait_ms(120); send("z"); want("T", 0, "z"); send("~[12;"); wait_ms(120); send("z"); want("T", 0, "z"); quiet_now("stalled sequences");
    // size changes redraw; the view is centred for the mouse
    send("~[8;50;160t"); state(1, 0, 0, "same size"); send("~[48;60;200;1200;1600t"); state(1, 1, 0, "in-band size report"); if (cols != 200 || rows != 60) bad("new size");
    repeat (3) @(negedge clk); send("~[<35;21;6M~[<35;20;5M~[<35;180;53M"); wantm(0, 0, 0, 0, 3, 0, 0); wantm(0, 0, 0, 0, 3, 0, 0); wantm(0, 0, 0, 0, 3, 159, 94);
    send("~[8;999;4000t"); if (cols != 511 || rows != 255) bad("size limit"); send("~[8;0;0t"); if (cols != 511) bad("size 0 accepted"); send("~[8;50;160t"); state(1, 2, 0, "sizes");
    byt(8'h0C); state(1, 1, 0, "Ctrl-L"); send("~[108;5u"); state(1, 1, 0, "Ctrl-L, kitty"); quiet_now("Ctrl-L");
    // heartbeat once a second, silence for 5 s means the terminal is gone
    n_beat = 0; repeat (7) begin wait_ms(1000); send("~[0n"); end if (n_beat != 7) bad($sformatf("%0d heartbeats in 7 s", n_beat)); state(1, 0, 0, "replying");
    wait_ms(4900); state(1, 0, 0, "4.9 s of silence"); wait_ms(200); state(0, 0, 0, "5.1 s of silence"); if (kbd_ext) bad("kbd_ext survives");
    // a key press wakes it: size question first, the key itself is not passed on, no answer: drawn anyway
    b0 = n_beat; byt(13); if (n_beat != b0 + 1) bad("no size question"); state(0, 0, 0, "waiting for the size"); wait_ms(160); state(1, 1, 0, "no size reply"); quiet_now("the waking key");
    // detach by key and by script; releases, replies and the mouse do not bring it back, a key press does
    send("~[?11u"); send("~[113;5u"); state(0, 0, 1, "Ctrl-Q"); n_beat = 0; send("~[113;5:2u~[113;5:3u~[57442;1:3u~[0n~[8;50;160t~[<35;5;5M"); wait_ms(3000); state(0, 0, 0, "after Ctrl-Q"); if (n_beat != 0) bad("heartbeat after detach"); quiet_now("detached");
    send("a"); send("~[8;40;100t"); state(1, 1, 0, "back again"); if (cols != 100 || rows != 40) bad("size after return"); quiet_now("the key that came back");
    byt(8'h11); state(0, 0, 1, "Ctrl-Q as a byte"); byt(13); wait_ms(200); state(1, 1, 0, "back"); byt(3); state(0, 0, 1, "Ctrl-C"); byt(13); wait_ms(200); state(1, 1, 0, "back");
    @(negedge clk) cmd_detach = 1; @(negedge clk) cmd_detach = 0; repeat (3) @(negedge clk); state(0, 0, 1, "detach by a script"); byt(13); wait_ms(200); state(1, 1, 0, "back");
    // noise never locks the parser up
    msdiv = 8; for (int r = 0; r < 300; r++) begin
      repeat ($urandom_range(60)) begin @(negedge clk) rx_valid = 1; rx_data = ($urandom() % 3) == 0 ? noise[$urandom() % 17] : 8'($urandom()); if (rx_data == "~") rx_data = 8'h1B; end
      @(negedge clk) rx_valid = 0; wait_ms(130); kq = {}; mq = {};
      if (!present) begin byt("a"); wait_ms(200); kq = {}; end
      if (!present) begin bad("does not come back after noise"); break; end
      send("k"); if (kq.size() != 1 || kq[0].code != "k") begin bad($sformatf("deaf after noise, round %0d", r)); break; end checks++;
    end
    if (errors == 0) $display("PASS %0d checks", checks);
    $finish;
  end
endmodule
