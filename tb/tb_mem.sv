// Memories, FIFO, entity RAM and world RAM against simple reference models.
`timescale 1ns / 1ps
`include "mem_path.svh"
module tb_mem;
  import clawd_pkg::*;
  import regs_pkg::*;
  logic clk = 0, rst = 1;
  always #5 clk = ~clk;
  int   errors = 0, checks = 0;
  task automatic bad(input string what);
    errors++;
    if (errors < 20) $display("FAIL %s at %0t", what, $time);
  endtask
  function automatic int rnd(input int n);
    return int'($urandom_range(n - 1));
  endfunction

  // ---------------------------------------------------------------- fifo_sync
  logic wr = 0, rd = 0, full, empty;
  logic [7:0] fd = 0, fq;
  logic [4:0] fcount;
  fifo_sync #(.W(8), .D(16)) u_fifo (.clk, .rst, .wr, .wdata(fd), .full, .rd, .rdata(fq), .empty, .count(fcount));
  byte unsigned model[$];
  int f_wrote = 0, f_read = 0, f_full = 0;
  always @(posedge clk) if (!rst) begin
    checks++;
    if (int'(fcount) != model.size()) bad($sformatf("fifo count %0d, expected %0d", fcount, model.size()));
    if (!empty && (model.size() == 0 || fq != model[0])) bad("fifo data");
    if (rd && !empty) begin void'(model.pop_front()); f_read++; end
    if (wr && !full) begin model.push_back(fd); f_wrote++; end
    if (full) f_full++;
  end

  // ---------------------------------------------------------- ram_sdp, lutram
  logic we = 0;
  logic [5:0] wa = 0, ra = 0;
  logic [15:0] wd = 0, q1, q2, ql;
  ram_sdp #(.W(16), .D(64), .LAT(1)) u_s1 (.clk, .we, .waddr(wa), .wdata(wd), .raddr(ra), .rdata(q1));
  ram_sdp #(.W(16), .D(64), .LAT(2)) u_s2 (.clk, .we, .waddr(wa), .wdata(wd), .raddr(ra), .rdata(q2));
  lutram  #(.W(16), .D(64)) u_l (.clk, .we, .waddr(wa), .wdata(wd), .raddr(ra), .rdata(ql));
  logic [15:0] sm [64];
  logic [15:0] e1, e2, el;
  int sn = 0;
  initial for (int i = 0; i < 64; i++) sm[i] = 0;
  always @(posedge clk) begin
    el = sm[ra];
    if (sn > 4) begin
      checks++;
      if (ql !== el) bad("lutram");
      if (q1 !== e1) bad("ram_sdp latency 1");
      if (q2 !== e2) bad("ram_sdp latency 2");
    end
    sn++;
    e2 = e1; e1 = sm[ra];
    if (we) sm[wa] = wd;
  end

  // -------------------------------------------------------- entity_ram (TDP)
  bus_t bus = '0;
  logic [15:0] erd, brd, wrd;
  logic [9:0] ba = 0; logic bwe = 0; logic [15:0] bwd = 0;
  entity_ram u_e (.clk, .rst, .bus, .rdata(erd), .b_addr(ba), .b_we(bwe), .b_wdata(bwd), .b_rdata(brd));
  logic [15:0] em [1024];
  initial for (int i = 0; i < 1024; i++) em[i] = 0;

  // ---------------------------------------------------------------- world_mem
  logic [NCLI-1:0] req = 0, gnt, rvalid;
  logic [NCLI-1:0][13:0] addr = '0;
  logic [15:0] wq;
  logic [NCLI-1:0][3:0] mt_id = '0;
  mapdesc_t [NCLI-1:0] mt;
  world_mem #(.WORLD_K(12)) u_w (.clk, .rst, .bus, .rdata(wrd), .req, .addr, .gnt, .rvalid, .rd(wq), .mt_id, .mt);
  logic [15:0] wm [16384];
  logic [15:0] mtb [32];
  initial begin
    for (int i = 0; i < 16384; i++) wm[i] = 0;
    $readmemh({`MEM_PATH, "world_b0.mem"}, wm, 0, 4095);          // the RAM starts with the maps of the game
    $readmemh({`MEM_PATH, "world_b1.mem"}, wm, 4096, 8191);
    $readmemh({`MEM_PATH, "world_b2.mem"}, wm, 8192, 12287);
    for (int i = 0; i < 32; i++) mtb[i] = 0;
  end
  // expected results travel in shift registers; index 0 is the newest
  logic [15:0] bexp [6], eexp [4], wexp [6];
  int          bkind [6], wcli [6];
  bit          eval [4];
  int          grants [NCLI];
  initial begin
    foreach (bkind[i]) begin bkind[i] = 0; wcli[i] = -1; end
    foreach (eval[i]) eval[i] = 0;
    foreach (grants[i]) grants[i] = 0;
  end
  always @(posedge clk) if (!rst) begin
    int k, winner;
    checks++;
    // results that must be visible now
    if (bkind[2] == 1 && (erd !== bexp[2] || wrd !== 0)) bad($sformatf("entity bus read %h, expected %h", erd, bexp[2]));
    if (bkind[2] == 2 && (wrd !== bexp[2] || erd !== 0)) bad($sformatf("world bus read %h, expected %h", wrd, bexp[2]));
    if (bkind[2] == 0 && (erd !== 0 || wrd !== 0)) bad("rdata not zero without a read");
    if (eval[1] && brd !== eexp[1]) bad("entity port B");
    for (int i = 0; i < NCLI; i++) if (rvalid[i] !== (wcli[2] == i)) bad($sformatf("rvalid %b, expected client %0d", rvalid, wcli[2]));
    if (wcli[2] >= 0 && wq !== wexp[2]) bad($sformatf("world port B %h, expected %h", wq, wexp[2]));
    for (int i = 0; i < NCLI; i++) begin
      if (mt[i].base !== mtb[{mt_id[i], 1'b0}][13:0] || {mt[i].wrap, mt[i].h, mt[i].w} !== mtb[{mt_id[i], 1'b1}]) bad("map table");
    end
    // arbitration
    winner = -1;
    for (int i = NCLI - 1; i >= 0; i--) if (req[i]) winner = i;
    for (int i = 0; i < NCLI; i++) if (gnt[i] !== (winner == i)) bad("grant");
    // new expectations
    for (int i = 5; i > 0; i--) begin bexp[i] = bexp[i-1]; bkind[i] = bkind[i-1]; wexp[i] = wexp[i-1]; wcli[i] = wcli[i-1]; end
    for (int i = 3; i > 0; i--) begin eexp[i] = eexp[i-1]; eval[i] = eval[i-1]; end
    k = 0;
    if (bus.re) begin
      if (bus.addr[15:10] == B_ENT[15:10]) begin k = 1; bexp[0] = em[bus.addr[9:0]]; end
      else if (bus.addr[15:14] == 2'b01) begin k = 2; bexp[0] = bus.addr[13:0] < 12288 ? wm[bus.addr[13:0]] : 0; end
      else if (bus.addr[15:5] == B_MAPTAB[15:5]) begin k = 2; bexp[0] = mtb[bus.addr[4:0]]; end
    end
    bkind[0] = k;
    wcli[0] = winner;
    if (winner >= 0) begin wexp[0] = addr[winner] < 12288 ? wm[addr[winner]] : 0; grants[winner]++; end
    eval[0] = !(bus.we && bus.addr == {B_ENT[15:10], ba});
    eexp[0] = em[ba];
    if (bus.we) begin
      if (bus.addr[15:10] == B_ENT[15:10]) em[bus.addr[9:0]] = bus.wdata;
      else if (bus.addr[15:14] == 2'b01) wm[bus.addr[13:0]] = bus.wdata;
      else if (bus.addr[15:5] == B_MAPTAB[15:5]) mtb[bus.addr[4:0]] = bus.wdata;
    end
    if (bwe) em[ba] = bwd;
  end

  // ------------------------------------------------------------------ stimuli
  always @(negedge clk) begin
    int phase;
    phase = int'($time / 40000) % 3;            // mostly writing, mostly reading, mixed
    wr = rnd(100) < (phase == 0 ? 85 : phase == 1 ? 20 : 50);
    rd = rnd(100) < (phase == 0 ? 20 : phase == 1 ? 85 : 50);
    fd = 8'($urandom);
    we = rnd(2) == 0; wa = 6'(rnd(12)); ra = 6'(rnd(12)); wd = 16'($urandom);
    // few addresses, so that collisions between ports are frequent
    bus.we = rnd(3) == 0; bus.re = !bus.we && rnd(2) == 0; bus.wdata = 16'($urandom);
    case (rnd(4))
      0: bus.addr = B_ENT + 16'(rnd(8));
      1: bus.addr = B_WORLD + 16'(rnd(4) * 4096 + rnd(4));
      2: bus.addr = B_MAPTAB + 16'(rnd(32));
      default: bus.addr = 16'h2000 + 16'(rnd(64));
    endcase
    ba = 10'(rnd(8)); bwd = 16'($urandom);
    bwe = rnd(4) == 0 && !((bus.we || bus.re) && bus.addr == B_ENT + 16'(ba));
    for (int i = 0; i < NCLI; i++) begin
      if (!req[i] || gnt[i]) begin req[i] = rnd(3) == 0; addr[i] = 14'(rnd(4) * 4096 + rnd(4)); end
      mt_id[i] = 4'(rnd(16));
    end
    if (rst) begin wr = 0; rd = 0; req = '0; bus = '0; bwe = 0; end
  end
  // a write by the bus in the same clock as a port B read of world RAM returns the old word: covered above

  initial begin
    repeat (5) @(posedge clk);
    @(negedge clk) rst = 0;
    repeat (60000) @(posedge clk);
    if (f_full < 100 || f_wrote < 5000 || grants[3] < 100) bad("stimulus too weak");
    if (errors == 0) $display("PASS %0d checks, fifo %0d bytes (%0d full clocks), grants %0d %0d %0d %0d", checks, f_read, f_full, grants[0], grants[1], grants[2], grants[3]);
    $finish;
  end
endmodule
