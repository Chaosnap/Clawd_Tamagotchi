// Runs a file of commands against one module: the test programs in tb/*_test.py write it and read what is printed.
//   W addr data    bus write                R addr n     prints n words from addr as "R addr data"
//   S              start, wait until done   D n          wait n clocks
//   X n v          test specific command, handled by `custom(n, v)` in the testbench
  task automatic bus_write(input logic [15:0] a, input logic [15:0] d);
    @(negedge clk); bus.we = 1; bus.re = 0; bus.addr = a; bus.wdata = d; @(negedge clk); bus.we = 0;
  endtask
  task automatic bus_read(input logic [15:0] a, output logic [15:0] d);
    @(negedge clk); bus.re = 1; bus.we = 0; bus.addr = a; @(negedge clk); bus.re = 0;
    if (rdata !== 0) $display("FAIL rdata is not 0 before its clock");
    @(negedge clk); @(negedge clk); d = rdata; @(negedge clk); if (rdata !== 0) $display("FAIL rdata is not 0 after its clock");
  endtask
  task automatic run_file();
    int f, n, a, v; string c, path; logic [15:0] d;
    if (!$value$plusargs("script=%s", path)) begin $display("FAIL no +script="); $finish; end
    f = $fopen(path, "r");
    if (f == 0) begin $display("FAIL cannot open %s", path); $finish; end
    while ($fscanf(f, "%s", c) == 1) begin
      case (c)
        "W": begin n = $fscanf(f, "%h %h", a, v); bus_write(16'(a), 16'(v)); end
        "R": begin n = $fscanf(f, "%h %d", a, v); for (int i = 0; i < v; i++) begin bus_read(16'(a + i), d); $display("R %04x %04x", 16'(a + i), d); end end
        "S": begin run_start(); end
        "D": begin n = $fscanf(f, "%d", a); repeat (a) @(negedge clk); end
        "X": begin n = $fscanf(f, "%d %d", a, v); custom(a, v); end
        default: begin $display("FAIL unknown command %s", c); $finish; end
      endcase
    end
    $fclose(f);
  endtask
