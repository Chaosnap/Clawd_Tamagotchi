// Behavioural model of the 16 MB SPI flash on the Arty A7 (single-bit commands only),
// including the clock pulses that STARTUPE2 swallows after configuration.
// Only the last 512 KB are stored; touching anything below is reported.
`timescale 1ns / 1ps
module spi_flash #(
  parameter int BUSY_NS = 20000      // time of a program or erase operation
) (
  input  logic cs_n,
  input  logic sck_in,
  input  logic mosi,
  output logic miso
);
  byte unsigned mem [0:524287];
  int swallowed = 0, errors = 0, programs = 0, erases = 0;
  logic sck;
  bit wel = 0, wip = 0;
  always @(posedge sck_in) if (swallowed < 3) swallowed++;
  assign sck = sck_in && swallowed >= 3;

  int           nbit = 0;
  byte unsigned sh = 0, cmd = 0, q = 8'hFF;
  logic [23:0]  a = 0;
  byte unsigned page [0:255];
  int           npage = 0;
  initial begin miso = 1; foreach (mem[i]) mem[i] = 8'hFF; end
  function automatic void err(input string s); errors++; $display("FAIL flash model: %s at %0t", s, $time); endfunction

  always @(negedge cs_n) begin nbit = 0; npage = 0; cmd = 0; a = 0; end
  always @(posedge sck) if (!cs_n) begin
    sh = {sh[6:0], mosi}; nbit++;
    if (nbit == 8) begin
      cmd = sh;
      if (wip && cmd != 8'h05) err("command while busy");
      if (!(cmd inside {8'h9F, 8'h03, 8'h06, 8'h02, 8'hD8, 8'h05})) err($sformatf("unknown command %h", cmd));
    end
    if (nbit == 16) a[23:16] = sh;
    if (nbit == 24) a[15:8] = sh;
    if (nbit == 32) a[7:0] = sh;
    if (cmd == 8'h02 && nbit > 32 && nbit % 8 == 0) begin page[(int'(a[7:0]) + npage) % 256] = sh; npage++; end
  end
  always @(negedge sck) if (!cs_n) begin
    #6;                                                // clock to output delay
    if (nbit >= 8 && nbit % 8 == 0)
      case (cmd)
        8'h9F: q = nbit == 8 ? 8'h20 : nbit == 16 ? 8'hBA : 8'h18;
        8'h05: q = {6'b0, wel, wip};
        8'h03: begin
          if (nbit >= 32) begin
            if (a < 24'hF80000) err("read below the save region");
            q = mem[(int'(a) + (nbit - 32) / 8) & 19'h7FFFF];
          end
        end
        default: q = 8'hFF;
      endcase
    miso = q[7 - nbit % 8];
  end
  always @(posedge cs_n) begin
    case (cmd)
      8'h06: if (nbit == 8) wel = 1; else err("write enable with extra bits");
      8'h02: begin
        if (!wel) err("program without write enable");
        if (nbit != 32 + 2048) err($sformatf("program with %0d bits", nbit));
        if (a < 24'hF80000) err("program below the save region");
        for (int i = 0; i < 256; i++) mem[(int'(a) & 19'h7FF00) + i] = mem[(int'(a) & 19'h7FF00) + i] & page[i];
        wel = 0; wip = 1; programs++;
      end
      8'hD8: begin
        if (!wel) err("erase without write enable");
        if (nbit != 32) err("erase with extra bits");
        if (a < 24'hF80000) err("erase below the save region");
        for (int i = 0; i < 65536; i++) mem[(int'(a) & 19'h70000) + i] = 8'hFF;
        wel = 0; wip = 1; erases++;
      end
      default: ;
    endcase
    cmd = 0;
  end
  always @(posedge wip) begin #(BUSY_NS); wip = 0; end
endmodule
