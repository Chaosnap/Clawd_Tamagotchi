// UART: every rate in both directions, clock tolerance, automatic rate change.
// See tb_uart_flow.sv for breaks, glitches, XOFF and sustained load.
`timescale 1ns / 1ps
module tb_uart_phy;
  logic clk = 0, rst = 1;
  always #6.25 clk = ~clk;                         // 80 MHz
  int errors = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask
  logic rxd = 1, txd, rx_valid, tx_valid = 0, tx_ready;
  logic [7:0] rx_data, tx_data = 0;
  logic [15:0] baud;
  uart_phy #(.CLK_MHZ(80), .BAUD_DEF(6)) dut (.clk, .rst, .rxd, .txd, .rx_valid, .rx_data, .tx_data, .tx_valid, .tx_ready, .baud);

  byte unsigned got[$];
  always @(posedge clk) if (rx_valid) got.push_back(rx_data);

  real rates [8] = '{115200.0, 230400.0, 460800.0, 921600.0, 1000000.0, 1500000.0, 2000000.0, 3000000.0};
  task automatic pc_send(input byte unsigned b, input real rate);
    real t; t = 1.0e9 / rate;
    rxd = 0; #(t);
    for (int i = 0; i < 8; i++) begin rxd = b[i]; #(t); end
    rxd = 1; #(t);
  endtask

  // PC side receiver: decodes txd at the rate it expects
  real pc_rate = 2000000.0;
  byte unsigned pc_got[$];
  int pc_frame = 0;
  initial forever begin
    byte unsigned b; real t;
    @(negedge txd); t = 1.0e9 / pc_rate;
    #(t * 0.5); if (txd !== 0) pc_frame++;
    for (int i = 0; i < 8; i++) begin #(t); b[i] = txd; end
    #(t); if (txd !== 1) pc_frame++;
    pc_got.push_back(b);
  end

  task automatic fpga_send(input byte unsigned b);
    @(negedge clk); while (!tx_ready) @(negedge clk);
    tx_valid = 1; tx_data = b; @(negedge clk) tx_valid = 0;
  endtask

  byte unsigned ref_q[$];
  int gap = 0, presses = 0;
  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0; #2000;
    if (baud != 20000) bad("power-up rate");
    for (int k = 0; k < 16; k++) begin
      int i; real r;
      i = k < 8 ? 7 - k : (k * 5 + 3) % 8;           // walk down, then jump around
      r = rates[i] * (1.0 + 0.015 * real'((k % 3) - 1));   // the PC's clock is up to 1.5 % off
      // the user presses Return a few times until the board answers
      for (int j = 0; j < 6 && baud != 16'(int'(rates[i] / 100.0)); j++) begin pc_send(8'h0D, r); #250000; end
      if (baud != 16'(int'(rates[i] / 100.0))) bad($sformatf("no lock to %0.0f, still %0d00", rates[i], baud));
      got = {}; ref_q = {};
      for (int j = 0; j < 200; j++) begin
        byte unsigned b; b = 8'($urandom); if (b == 8'h13) b = 8'h55;
        ref_q.push_back(b); pc_send(b, r);
        if (j % 17 == 0) begin gap = int'($urandom() % 3000); #(gap); end
      end
      #20000;
      if (got.size() != ref_q.size()) bad($sformatf("rate %0.0f: received %0d of %0d", rates[i], got.size(), ref_q.size()));
      else foreach (ref_q[j]) if (got[j] != ref_q[j]) begin bad($sformatf("rate %0.0f byte %0d: %h, sent %h", rates[i], j, got[j], ref_q[j])); break; end
      if (baud != 16'(int'(rates[i] / 100.0))) bad($sformatf("lost the lock at %0.0f", rates[i]));
      pc_rate = r; pc_got = {}; pc_frame = 0; ref_q = {};
      for (int j = 0; j < 100; j++) begin byte unsigned b; b = 8'($urandom); ref_q.push_back(b); fpga_send(b); end
      #(1.2e9 / rates[i] * 1000.0);
      if (pc_got.size() != 100 || pc_frame != 0) bad($sformatf("rate %0.0f: PC got %0d of 100, %0d framing errors", rates[i], pc_got.size(), pc_frame));
      else foreach (ref_q[j]) if (pc_got[j] != ref_q[j]) begin bad("transmitted data"); break; end
    end
    // every change from one rate to another
    for (int i = 0; i < 8; i++) for (int j = 0; j < 8; j++) if (i != j) for (int leg = 0; leg < 2; leg++) begin
      int k, n; real r;
      k = leg == 0 ? i : j; n = 0;
      r = rates[k] * (1.0 + 0.01 * real'(((i + j) % 3) - 1));
      while (n < 6 && baud != 16'(int'(rates[k] / 100.0))) begin pc_send(8'h0D, r); #150000; n++; end
      if (baud != 16'(int'(rates[k] / 100.0))) bad($sformatf("no lock to %0.0f from %0d00", rates[k], baud));
      if (n > presses) presses = n;
      got = {}; pc_send(8'h77, r); pc_send(8'h20, r); pc_send(8'h30, r); pc_send(8'h30, r); #20000;
      if (got.size() != 4 || got[0] != 8'h77 || got[1] != 8'h20 || got[3] != 8'h30) bad($sformatf("after the change to %0.0f", rates[k]));
    end
    if (presses > 3) bad($sformatf("%0d key presses needed", presses));
    if (errors == 0) $display("PASS all 56 rate changes, at most %0d key presses", presses);
    $finish;
  end
endmodule
