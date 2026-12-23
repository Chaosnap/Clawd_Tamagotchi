// RESET button: starts the world again when it is let go after 2^SHORT to 2^LONG clocks (52 ms to 1.7 s at 80 MHz).
// With jumper JP2 in place the USB bridge pulls the same line low, for a moment or as long as a program has the serial
// port open. Neither may disturb the world. See docs/spec/HARDWARE.md section 1.
module reset_button #(
  parameter int SHORT = 22,
  parameter int LONG  = 27
) (
  input  logic clk,
  input  logic key_n,        // the line itself, low while the button is down
  output logic rst           // 127 clocks long
);
  (* ASYNC_REG = "TRUE" *) logic [1:0] sync;
  logic [LONG:0] down;       // how long the line has been low, stops at 2^LONG
  logic [6:0]    left;
  initial begin
    sync = '0;
    down = '0;
    left = '0;
    rst  = 1'b0;
  end

  always @(posedge clk) begin
    sync <= {sync[0], !key_n};
    if (!sync[1])         down <= '0;
    else if (!down[LONG]) down <= down + 1'b1;
    if (!sync[1] && !down[LONG] && down[LONG-1:SHORT] != '0) left <= '1;
    else if (left != '0)                                     left <= left - 1'b1;
    rst <= left != '0;
  end
endmodule
