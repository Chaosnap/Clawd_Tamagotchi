// UART at 2 Mbaud: breaks, glitches, XOFF, back-to-back traffic with a full FIFO.
`timescale 1ns / 1ps
module tb_uart_flow;
  logic clk = 0, rst = 1;
  always #6.25 clk = ~clk;                         // 80 MHz
  int errors = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask
  logic rxd = 1, txd, rx_valid, tx_valid = 0, tx_ready, tx_low;
  logic [7:0] rx_data, tx_data = 0;
  logic [15:0] baud;
  uart_phy #(.CLK_MHZ(80), .BAUD_DEF(6)) dut (.clk, .rst, .rxd, .txd, .rx_valid, .rx_data, .tx_data, .tx_valid, .tx_ready, .tx_low, .baud);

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

  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0; #2000;
    // a break and short glitches change nothing for long
    pc_send(8'h0D, 2.0e6); #250000; pc_send(8'h0D, 2.0e6); #250000;
    if (baud != 20000) bad("not back at 2M");
    rxd = 0; #500000 rxd = 1; #300000;
    pc_send(8'h0D, 2.0e6); #250000;
    if (baud != 20000) bad("break changed the rate");
    got = {};
    repeat (20) begin rxd = 0; #30 rxd = 1; #2000; end
    pc_send(8'h41, 2.0e6); #20000;
    if (got.size() != 1 || got[0] != 8'h41) bad("glitches disturb the receiver");
    // XOFF stops after the current byte, another key resumes at once, XON is swallowed then
    pc_rate = 2.0e6; pc_got = {}; got = {};
    fork
      for (int j = 0; j < 400; j++) fpga_send(8'(j));
      begin
        int n; #300000; pc_send(8'h13, 2.0e6); #20000; n = pc_got.size(); #300000;
        if (pc_got.size() != n) bad("XOFF ignored");
        pc_send(8'h11, 2.0e6); #300000; if (pc_got.size() <= n) bad("no resume");
      end
    join
    #3000000;
    if (pc_got.size() != 400) bad($sformatf("%0d of 400 bytes after XOFF", pc_got.size()));
    if (got.size() != 0) bad("flow control bytes were passed on");
    // XOFF without resume ends by itself after 100 ms
    pc_send(8'h13, 2.0e6); #20000; pc_got = {}; for (int j = 0; j < 10; j++) fpga_send(8'(j));
    #90000000; if (pc_got.size() != 0) bad("pause too short"); #11000000; if (pc_got.size() != 10) bad("pause does not end");
    // plain Ctrl-Q is passed on
    pc_send(8'h11, 2.0e6); #20000; if (got.size() != 1 || got[0] != 8'h11) bad("Ctrl-Q lost");
    // sustained load: FIFO full, no byte lost, close to the line rate
    begin
      realtime t0; pc_got = {}; t0 = $realtime;
      for (int j = 0; j < 6000; j++) fpga_send(8'(j * 7));
      while (pc_got.size() < 6000 && $realtime - t0 < 40.0e6) #10000;
      if (pc_got.size() != 6000) bad("bytes lost under load");
      foreach (pc_got[j]) if (pc_got[j] != 8'(j * 7)) begin bad("wrong data under load"); break; end
      if (errors == 0) $display("PASS sustained %0.1f kB/s at 2 Mbaud", 6000.0 / (($realtime - t0) / 1.0e6));
    end
    $finish;
  end
endmodule
