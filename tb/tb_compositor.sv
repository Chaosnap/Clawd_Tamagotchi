// Drives the compositor from a command file (tb/compositor_test.py). The engines are replaced by lists of plots.
`timescale 1ns / 1ps
module tb_compositor;
  import clawd_pkg::*;
  logic clk = 0, rst = 1, start = 0, busy; always #5 clk = ~clk;
  bus_t bus = '0; logic [15:0] rdata, r0, r1, r2, tick_cnt = 0; assign rdata = r0 | r1 | r2; view_t view;
  logic d_req, o_req; logic [13:0] d_wa, o_wa; logic [3:0] d_mid; logic [NCLI-1:0] gnt, rv; logic [15:0] rd, ent_rdata, bb_data; mapdesc_t [NCLI-1:0] mt;
  logic [9:0] ent_addr; logic [12:0] bb_addr = 0; logic signed [8:0] scroll_dx; logic signed [6:0] scroll_dy;
  logic [2:0] go, eb; plot_t [2:0] pl;
  compositor dut (.clk, .rst, .bus, .rdata(r0), .start, .busy, .tick_cnt, .rng(32'h0), .view, .wm_req(d_req), .wm_addr(d_wa), .wm_gnt(gnt[0]), .wm_rvalid(rv[0]), .wm_rd(rd),
    .mt_id(d_mid), .mt(mt[0]), .ent_addr, .ent_rdata, .ca_draw(go[0]), .ca_busy(eb[0]), .ca_plot(pl[0]), .life_draw(go[1]), .life_busy(eb[1]), .life_plot(pl[1]),
    .part_draw(go[2]), .part_busy(eb[2]), .part_plot(pl[2]), .bb_addr, .bb_data, .scroll_dx, .scroll_dy, .x_addr, .x_data);
  // the spare bits of the picture memory are read all the time, also while it draws
  logic [11:0] x_addr = 0, x1 = 0, x2 = 0, x3 = 0; logic [15:0] x_data, spare [0:4095]; int xn = 0, xbad = 0; initial $readmemh("mem/spare.mem", spare);
  always @(posedge clk) begin
    x_addr <= 12'($urandom); x1 <= x_addr; x2 <= x1; x3 <= x2; xn++;
    if (xn > 8 && x_data !== spare[x3] && xbad < 5) begin xbad++; $display("FAIL spare word %0d is %h, expected %h", x3, x_data, spare[x3]); end
  end
  world_mem #(.WORLD_K(4)) u_w (.clk, .rst, .bus, .rdata(r1), .req({2'b0, o_req, d_req}), .addr({28'b0, o_wa, d_wa}), .gnt, .rvalid(rv), .rd, .mt_id({12'b0, d_mid}), .mt);
  entity_ram u_e (.clk, .rst, .bus, .rdata(r2), .b_we(1'b0), .b_addr(ent_addr), .b_wdata(16'h0), .b_rdata(ent_rdata));
  always @(posedge clk) begin o_req <= $urandom_range(3) == 0; o_wa <= 14'($urandom); end

  logic [29:0] list [0:2][0:255]; int cnt [0:2] = '{0, 0, 0};
  generate for (genvar g = 0; g < 3; g++) begin : g_src
    int left = 0;
    always @(posedge clk) begin
      pl[g] <= '0; eb[g] <= left > 0;
      if (go[g]) begin left <= cnt[g] + 1; eb[g] <= 1; end
      else if (left > 0) begin
        if (left > 1 && $urandom_range(3) != 0) begin pl[g] <= {1'b1, list[g][cnt[g] - left + 1]}; left <= left - 1; end
        else if (left == 1) begin left <= 0; eb[g] <= 0; end
      end
      if (rst) begin left <= 0; eb[g] <= 0; end
    end
  end endgenerate

  int worst = 0;
  task automatic run_start(); int n = 0;
    @(negedge clk); start = 1; @(negedge clk); start = 0;
    if (!busy) $display("FAIL busy is late");
    while (busy) begin @(negedge clk); n++; if (n > 400000) begin $display("FAIL hangs"); $finish; end end
    if (n > worst) worst = n;
    $display("H %0d %0d", scroll_dx, scroll_dy);
    for (int r = 0; r < 48; r++) begin
      $write("P ");
      for (int c = 0; c < 162; c++) begin bb_addr = 13'(r * 160 + c); if (c >= 2) $write("%04x", bb_data); @(negedge clk); end
      $write("\n");
    end
  endtask
  // 3 tick; 4 add a plot {source, x, y, colour}; 5 forget the plots
  logic [31:0] w;
  task automatic custom(input int n, input int v);
    case (n)
      3: tick_cnt = 16'(v);
      4: begin w = v; list[w[31:30]][cnt[w[31:30]]] = w[29:0]; cnt[w[31:30]]++; end
      default: for (int i = 0; i < 3; i++) cnt[i] = 0;
    endcase
  endtask
  `include "bus_script.svh"
  initial begin
    repeat (5) @(negedge clk); rst = 0; run_file(); $display("CLOCKS %0d", worst); $display("END"); $finish;
  end
endmodule
