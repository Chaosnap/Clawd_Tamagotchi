// Flash engine against a flash model: id, erase, program, read back, arm rules, timeout.
`timescale 1ns / 1ps
module tb_flash_ctrl;
  import clawd_pkg::*;
  import regs_pkg::*;
  logic clk = 0, rst = 1;
  always #6.25 clk = ~clk;
  int errors = 0, checks = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask
  bus_t bus = '0; logic [15:0] rdata; logic ms = 0, cs_n, sck, mosi, miso, miso_f, stuck = 0;
  assign miso = stuck ? 1'b1 : miso_f;
  flash_ctrl dut (.clk, .rst, .bus, .rdata, .ms, .spi_cs_n(cs_n), .spi_sck(sck), .spi_mosi(mosi), .spi_miso(miso));
  spi_flash fl (.cs_n, .sck_in(sck), .mosi, .miso(miso_f));
  int msdiv = 0, msper = 80000;
  always @(posedge clk) begin msdiv = msdiv + 1; ms <= msdiv >= msper; if (msdiv >= msper) msdiv = 0; end

  task automatic wr(input logic [15:0] a, input logic [15:0] v);
    @(negedge clk) bus = '{we: 1, re: 0, addr: a, wdata: v}; @(negedge clk) bus = '0;
  endtask
  task automatic rd(input logic [15:0] a, output logic [15:0] v);
    @(negedge clk) bus = '{we: 0, re: 1, addr: a, wdata: 0}; @(negedge clk) bus = '0;
    @(negedge clk); @(negedge clk) v = rdata; @(negedge clk) if (rdata !== 0) bad("rdata not released");
  endtask
  task automatic run(input int c, input int want_refused = 0);
    logic [15:0] s; int g;
    wr(A_FCMD, 16'(c)); g = 0;
    do begin rd(A_FSTAT, s); g++; end while (s[0] && g < 200000);
    if (s[0]) bad("never ready"); if (int'(s[1]) != want_refused) bad($sformatf("command %0d: refused = %0d", c, s[1])); if (s[2]) bad("still armed after a command");
  endtask
  task automatic arm(); wr(A_FARM, 16'hC1A0); wr(A_FARM, 16'h5AFE); endtask

  logic [15:0] v, data [128];
  int pg;
  initial begin
    repeat (4) @(posedge clk); @(negedge clk) rst = 0;
    do rd(A_FSTAT, v); while (v[0]);
    if (fl.swallowed != 3) bad("no dummy clocks after reset");
    run(4); rd(A_FID_HI, v); if (v != 16'h20BA) bad($sformatf("id %h", v)); rd(A_FID_LO, v); if (v != 16'h1800) bad("capacity");
    // nothing is erased or programmed without arming
    run(2, 1); run(3, 1);
    wr(A_FARM, 16'h5AFE); run(2, 1);
    wr(A_FARM, 16'hC1A0); run(2, 1);
    wr(A_FARM, 16'hC1A0); wr(A_FPAGE, 5); wr(A_FARM, 16'h5AFE); run(3, 1);
    wr(A_FARM, 16'hC1A0); wr(A_FARM, 16'h5AFF); run(3, 1);
    arm(); wr(A_FPAGE, 6); run(2, 1);
    run(0, 1); run(7, 1);
    if (fl.erases + fl.programs != 0) bad("flash changed without arming");
    // buffer access
    for (int i = 0; i < 128; i++) wr(B_FBUF + 16'(i), 16'(i * 257));
    for (int i = 0; i < 128; i++) begin rd(B_FBUF + 16'(i), v); if (v != 16'(i * 257)) bad("buffer"); end
    // program and read back pages in all sectors
    for (int k = 0; k < 12; k++) begin
      pg = k == 0 ? 0 : k == 1 ? 2047 : int'($urandom() % 2048);
      wr(A_FPAGE, 16'(pg)); rd(A_FPAGE, v); if (v != 16'(pg)) bad("page register");
      arm(); rd(A_FSTAT, v); if (!v[2]) bad("not armed"); run(2);
      run(1); for (int i = 0; i < 128; i++) begin rd(B_FBUF + 16'(i), v); if (v != 16'hFFFF) begin bad("not erased"); break; end end
      for (int i = 0; i < 128; i++) begin data[i] = 16'($urandom()); wr(B_FBUF + 16'(i), data[i]); end
      arm(); run(3); run(3, 1);
      if (fl.mem[pg * 256] != data[0][7:0] || fl.mem[pg * 256 + 1] != data[0][15:8] || fl.mem[pg * 256 + 255] != data[127][15:8]) bad("byte order or address");
      for (int i = 0; i < 128; i++) wr(B_FBUF + 16'(i), 0);
      run(1); for (int i = 0; i < 128; i++) begin rd(B_FBUF + 16'(i), v); checks++; if (v != data[i]) begin bad($sformatf("page %0d word %0d: %h, wrote %h", pg, i, v, data[i])); break; end end
    end
    if (fl.erases != 12 || fl.programs != 12) bad("number of operations");
    // a command while busy is refused, the running one goes on
    wr(A_FCMD, 1); repeat (50) @(posedge clk); wr(A_FCMD, 1); rd(A_FSTAT, v); if (v[1:0] != 2'b11) bad("second command accepted");
    do rd(A_FSTAT, v); while (v[0]);
    // RESET in the middle of an erase: the engine is not ready before the flash is
    wr(A_FPAGE, 16'd512); arm(); wr(A_FCMD, 2);
    wait (fl.wip); repeat (100) @(posedge clk); @(negedge clk) rst = 1; repeat (127) @(negedge clk); rst = 0;
    do rd(A_FSTAT, v); while (v[0]);
    if (fl.wip || v[1]) bad("ready after a reset although the flash was busy");
    run(4); rd(A_FID_HI, v); if (v != 16'h20BA) bad("id after the reset");
    // a dead flash ends in an error after 5 s (time runs 1000 times faster here)
    msper = 80; stuck = 1; arm(); run(2, 1); stuck = 0;
    if (fl.errors != 0) errors += fl.errors;
    if (errors == 0) $display("PASS %0d words written and read back, all refusals", checks);
    $finish;
  end
endmodule
