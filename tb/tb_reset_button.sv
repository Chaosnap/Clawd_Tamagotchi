// RESET button: only a press of the right length starts the world again, once, after it has ended.
`timescale 1ns / 1ps
module tb_reset_button;
  localparam int SHORT = 5, LONG = 9;
  logic clk = 0, key_n = 1, rst;
  always #5 clk = ~clk;
  reset_button #(.SHORT(SHORT), .LONG(LONG)) dut (.*);
  int bad = 0, presses = 0;

  // The line is low for n clocks. Resets may only come afterwards.
  task automatic press(int n, bit want);
    int len = 0, runs = 0;
    bit was = 0;
    presses++;
    @(negedge clk) key_n = 0;
    repeat (n) @(negedge clk) if (rst) bad++;
    key_n = 1;
    repeat (400) @(negedge clk) begin
      if (rst) len++;
      if (rst && !was) runs++;
      was = rst;
    end
    if (runs != int'(want) || len != (want ? 127 : 0)) begin
      bad++;
      $display("FAIL press of %0d clocks: %0d resets, %0d clocks", n, runs, len);
    end
  endtask

  initial begin
    repeat (50) @(negedge clk) if (rst) bad++;
    for (int n = 1; n < 700; n = n < 40 || (n > 500 && n < 520) ? n + 1 : n + 37) press(n, n >= 2 ** SHORT && n < 2 ** LONG);
    press(5000, 0);
    press(100, 1);
    if (bad == 0) $display("PASS %0d presses", presses);
    else $display("FAIL %0d errors", bad);
    $finish;
  end
endmodule
