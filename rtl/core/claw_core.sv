// CLAW: a barrel processor with 32 hardware threads. HARDWARE.md section 5.
//
// Every clock issues one instruction of the next thread in turn. A thread has at most one
// instruction in flight, so there are no hazards, no forwarding and no stalls, and long
// operations are simply long pipelines. An instruction that cannot be served now (divider,
// lock or spawn port busy) leaves everything as it was and runs again 32 clocks later.
//
//   stage 0      pick the thread, wake it if its time has come
//   stage 1..4   fetch
//   stage 5      operands: TOS (a), next (b), third (c), return address
//   stage 6..8   ALU, multiplier, data RAM, bus address, thread-local words
//   stage 9..11  results of code memory, data RAM, multiplier, spare picture bits and bus join
//   stage 23     results of divider, HASH and NOISE join
//   stage 25     write back
module claw_core
  import clawd_pkg::*;
  import isa_pkg::*;
#(
  parameter int CODE_K = 20           // code memory in units of 1024 words
) (
  input  logic        clk,
  input  logic        rst,
  input  logic        tick,      // advance the thread clock, wake due threads
  output logic        idle,      // no thread wants to run
  output logic [31:0] live,      // threads that are not halted
  input  logic [31:0] rng,
  output bus_t        bus,       // registered
  input  logic [15:0] bus_rdata, // valid 4 clocks after bus.re
  output logic [11:0] x_addr,    // constants in the spare bits of the picture memory
  input  logic [15:0] x_data,    // 3 clocks after x_addr
  output logic        dbg_valid,
  output logic [4:0]  dbg_tid,
  output logic [15:0] dbg_data
);
  localparam int S_WB = 25;
  localparam logic [1:0] HALTED = 2'd0, RUNNING = 2'd1, SLEEPING = 2'd2;

  /* verilator lint_off UNUSEDSIGNAL */   // the operand bits of the instruction
  function automatic logic is_alu(input logic [17:0] i, input logic [5:0] op);
    is_alu = i[17:15] == 3'b111 && i[13:8] == op;
  endfunction
  function automatic logic is_mop(input logic [17:0] i, input logic [2:0] m);
    is_mop = i[17:16] == 2'b01 && i[15:13] == m;
  endfunction
  /* verilator lint_on UNUSEDSIGNAL */

  // -------------------------------------------------- thread state, stage 0
  typedef struct packed {                 // LUT RAM word per thread
    logic [14:0] pc;
    logic [15:0] tos;
    logic [4:0]  dsp;                     // elements on the data stack, TOS included
    logic [4:0]  rsp;                     // return addresses
  } ctx_t;
  logic [1:0]  st [0:31];
  logic [4:0]  slot;
  logic [15:0] now, wake_q;
  ctx_t        ctx_q, ctx_d;
  logic        ctx_we, wake_we;
  logic [4:0]  wb_t;
  logic [15:0] wake_d;
  lutram #(.W($bits(ctx_t)), .D(32)) u_ctx  (.clk, .we(ctx_we), .waddr(wb_t), .wdata(ctx_d), .raddr(slot), .rdata(ctx_q));
  lutram #(.W(16), .D(32))           u_wake (.clk, .we(wake_we), .waddr(wb_t), .wdata(wake_d), .raddr(slot), .rdata(wake_q));

  // a pending SPAWN or KILL, applied when the barrel reaches that thread
  logic        rq_v, rq_kill, rq_boot, apply, due;
  logic [4:0]  rq_t;
  logic [14:0] rq_pc;
  logic [10:0] rq_arg;
  logic [15:0] late;
  assign apply = rq_v && rq_t == slot;
  assign late  = now - wake_q;
  assign due   = st[slot] == SLEEPING && !late[15];

  // ------------------------------------------------------- pipeline registers
  typedef struct packed {
    logic [4:0]  t;
    logic [14:0] pc;
    logic [15:0] a;
    logic [4:0]  dsp, rsp;
  } fetch_t;
  typedef struct packed {
    logic [4:0]  t;
    logic [14:0] pc;
    logic [17:0] ir;
    logic [15:0] a, b, c;                 // TOS and the two elements below
    logic [14:0] ra;
    logic [4:0]  dsp, rsp;
  } ins_t;
  fetch_t         f [1:4];
  ins_t           p [5:12];
  logic [S_WB:1]  vld;                    // an instruction
  logic [S_WB:1]  req;                    // a SPAWN or KILL that is being applied
  logic [S_WB:7]  rep;                    // could not be served, run it again

  logic [17:0] ir, ldc_q;
  logic [15:0] nos, third;
  logic [14:0] ra;
  logic        ds_we, rs_we;
  logic [8:0]  ds_wa, rs_wa;
  logic [15:0] ds_wd;
  logic [14:0] rs_wd;
  rom_banked #(.W(18), .KWORDS(CODE_K), .AW(15), .INIT("code")) u_code (
    .clk, .a_addr(f[1].pc), .a_rdata(ir), .b_addr(p[5].a[14:0]), .b_rdata(ldc_q));      // stage 4; stage 8
  lutram #(.W(16), .D(512)) u_ds0 (.clk, .we(ds_we), .waddr(ds_wa), .wdata(ds_wd), .raddr({f[4].t, 4'(f[4].dsp - 5'd2)}), .rdata(nos));
  lutram #(.W(16), .D(512)) u_ds1 (.clk, .we(ds_we), .waddr(ds_wa), .wdata(ds_wd), .raddr({f[4].t, 4'(f[4].dsp - 5'd3)}), .rdata(third));
  lutram #(.W(15), .D(512)) u_rs  (.clk, .we(rs_we), .waddr(rs_wa), .wdata(rs_wd), .raddr({f[4].t, 4'(f[4].rsp - 5'd1)}), .rdata(ra));

  always_ff @(posedge clk) begin
    f[1] <= apply ? {slot, rq_pc, 5'b0, rq_arg, 4'b0, !rq_boot, 5'd0} : {slot, ctx_q};
    for (int i = 2; i <= 4; i++) f[i] <= f[i-1];
    p[5] <= {f[4].t, f[4].pc, ir, f[4].a, nos, third, ra, f[4].dsp, f[4].rsp};
    for (int i = 6; i <= 12; i++) p[i] <= p[i-1];
    vld <= {vld[S_WB-1:1], !apply && (st[slot] == RUNNING || due)};
    req <= {req[S_WB-1:1], apply};
    if (rst) begin
      vld <= '0;
      req <= '0;
    end
  end

  ins_t e;                                // stage 5
  assign e = p[5];

  // ------------------------------------------------------ data RAM and bus
  logic [15:0] ea, wd, mem_a, mem_d, dram_q;
  logic        is_rd, is_wr, dram_we, is_dram;
  assign is_dram = ea[15:12] == 4'd0;
  always_comb begin
    ea = {3'b0, e.ir[12:0]};
    if (is_mop(e.ir, MOP_LDX) || is_mop(e.ir, MOP_STX)) ea = e.a + {3'b0, e.ir[12:0]};
    if (is_alu(e.ir, OP_LDE) || is_alu(e.ir, OP_STE))   ea = {6'b000100, e.a[5:0], e.ir[3:0]};
    if (is_mop(e.ir, MOP_TLS)) ea = {6'b0, e.ir[9:0]};                 // CLRG, ONEG
    if (is_alu(e.ir, OP_LDC))  ea = {4'b0, e.a[11:0]};                 // constants in the data RAM
    is_rd = is_mop(e.ir, MOP_LDG) || is_mop(e.ir, MOP_LDX) || is_alu(e.ir, OP_LDE);
    is_wr = is_mop(e.ir, MOP_STG) || is_mop(e.ir, MOP_STX) || is_alu(e.ir, OP_STE) || (is_mop(e.ir, MOP_TLS) && (e.ir[12:10] == TLS_CLRG || e.ir[12:10] == TLS_ONEG));
    wd    = is_mop(e.ir, MOP_STG) ? e.a : is_mop(e.ir, MOP_TLS) ? {15'b0, e.ir[11]} : e.b;
  end
`ifdef VERILATOR
  // Back door for the simulator: one bus access while no thread runs
  logic        sim_re    /* verilator public_flat_rw */ = 1'b0;
  logic        sim_we    /* verilator public_flat_rw */ = 1'b0;
  logic [15:0] sim_addr  /* verilator public_flat_rw */ = '0;
  logic [15:0] sim_wdata /* verilator public_flat_rw */ = '0;
`else
  logic        sim_re, sim_we;
  logic [15:0] sim_addr, sim_wdata;
  assign {sim_re, sim_we, sim_addr, sim_wdata} = '0;
`endif
  always_ff @(posedge clk) begin
    mem_a     <= ea;
    mem_d     <= wd;
    dram_we   <= vld[5] && is_wr && is_dram;
    bus.we    <= vld[5] && is_wr && !is_dram;
    bus.re    <= vld[5] && is_rd && !is_dram;
    bus.addr  <= ea;
    bus.wdata <= wd;
    if (sim_re || sim_we) begin
      mem_a   <= sim_addr;
      mem_d   <= sim_wdata;
      dram_we <= sim_we && sim_addr[15:12] == 4'd0;
      bus     <= {sim_we && sim_addr[15:12] != 4'd0, sim_re && sim_addr[15:12] != 4'd0, sim_addr, sim_wdata};
    end
    if (rst) begin
      dram_we <= 1'b0;
      bus.we  <= 1'b0;
      bus.re  <= 1'b0;
    end
  end
  ram_sdp #(.W(16), .D(4096), .LAT(2), .INIT("data.mem")) u_data (
    .clk, .we(dram_we), .waddr(mem_a[11:0]), .wdata(mem_d), .raddr(mem_a[11:0]), .rdata(dram_q));   // stage 8

  // ----------------------------------------------------------- thread-local words
  logic [15:0] tls_q, tls_wd;
  logic        tls_we;
  logic [10:0] tls_wa;
  ram_sdp #(.W(16), .D(2048), .LAT(2)) u_tls (
    .clk, .we(tls_we), .waddr(tls_wa), .wdata(tls_wd), .raddr({e.t, e.ir[5:0]}), .rdata(tls_q));    // stage 7
  always_ff @(posedge clk) begin
    tls_we <= vld[7] && is_mop(p[7].ir, MOP_TLS) && p[7].ir[12:10] != TLS_LDL && p[7].ir[12:10] != TLS_CLRG && p[7].ir[12:10] != TLS_ONEG && !rst;
    tls_wa <= {p[7].t, p[7].ir[5:0]};
    tls_wd <= p[7].ir[12:10] == TLS_INCL || p[7].ir[12:10] == TLS_SETL ? (p[7].ir[12] ? 16'd0 : tls_q) + {{12{p[7].ir[9]}}, p[7].ir[9:6]} : p[7].a;
  end

  // -------------------------------------------------------------- random numbers
  logic [31:0] lfsr;
  logic [15:0] rnd16;
  rng32 #(.SEED(32'h9E3779B9)) u_rnd (.clk, .rst, .stir(rng[31]), .q(lfsr));
  always_ff @(posedge clk) rnd16 <= lfsr[23:8];

  // ----------------------------------------------- multiplier, stage 5 to 8
  logic signed [16:0] ma, mb;
  logic signed [33:0] mm, mp;
  always_ff @(posedge clk) begin
    ma <= is_alu(e.ir, OP_RNDN) ? {1'b0, rnd16} : is_alu(e.ir, OP_MULI) ? {9'b0, e.ir[7:0]} : {e.b[15], e.b};
    mb <= is_alu(e.ir, OP_RNDN) ? {1'b0, e.a} : {e.a[15], e.a};
    mm <= ma * mb;
    mp <= mm;
  end

  // ------------------- divider: one bit per clock, stage 6 to 22, one user at a time
  logic [15:0] quo, rem, dsr;
  logic [4:0]  div_n;
  logic [16:0] div_r, div_d;
  logic        want_div, no_div;
  assign want_div = vld[5] && (is_alu(e.ir, OP_DIVU) || is_alu(e.ir, OP_MODU));
  assign div_r    = {rem, quo[15]};
  assign div_d    = div_r - {1'b0, dsr};
  always_ff @(posedge clk) begin
    no_div <= want_div && div_n != 5'd0;
    if (div_n != 5'd0) begin
      div_n <= div_n - 1'b1;
      rem   <= div_d[16] ? div_r[15:0] : div_d[15:0];
      quo   <= {quo[14:0], !div_d[16]};
    end else if (want_div) begin
      div_n <= 5'd16;
      rem   <= '0;
      quo   <= e.b;
      dsr   <= e.a;
    end
    if (rst) div_n <= '0;
  end

  // -------------------------------------------------- HASH, NOISE: stage 5 to 22
  logic [15:0] hash_q;
  logic [7:0]  noise_q;
  logic        is_hash;
  assign is_hash = is_alu(e.ir, OP_HASH);
  claw_core_noise u_noise (.clk, .is_hash, .x(e.b), .y(e.a), .hash(hash_q), .noise(noise_q));

  // ------------------------------------------------------------ ALU, stage 5 and 6
  typedef enum logic [2:0] {R_SUM, R_CMP, R_MIN, R_MAX, R_SHF, R_MSC} rsel_t;
  logic        neg, sgnd, eq6, shl, sar, c_eq, c_lt, c_inv, c_eq6, c_lt6, c_inv6;
  logic [15:0] ax, ay, sh_in, sh_v, sh_o, shf6, msc6, msc;
  logic [16:0] sum6;
  logic [3:0]  sh_n;
  logic [6:0]  sq;
  rsel_t       rs, rs6;
  assign sq = sin_quarter(e.a[6] ? 7'd64 - {1'b0, e.a[5:0]} : {1'b0, e.a[5:0]});
  always_comb begin
    // adder: b + a, b - a, a + imm, a - imm, 0 - a
    ax   = e.b;
    ay   = e.a;
    neg  = 1'b1;
    sgnd = 1'b1;
    rs   = R_MSC;
    c_eq = 1'b0;                             // compare result = (eq & c_eq | less & c_lt) ^ c_inv
    c_lt = 1'b0;
    c_inv = 1'b0;
    msc  = e.a;
    if (e.ir[17:16] == 2'b00) msc = e.ir[15:0];
    else if (e.ir[17:16] == 2'b01)
      case (e.ir[15:13])
        MOP_ADDI: begin ax = e.a; ay = {{3{e.ir[12]}}, e.ir[12:0]}; neg = 1'b0; rs = R_SUM; end
        MOP_CMPI: begin ax = e.a; ay = {{4{e.ir[11]}}, e.ir[11:0]}; rs = R_CMP; c_eq = !e.ir[12]; c_lt = e.ir[12]; end
        MOP_ANDI: msc = e.a & {3'b0, e.ir[12:0]};
        default: ;
      endcase
    else
      case (e.ir[13:8])
        OP_ADD:  begin rs = R_SUM; neg = 1'b0; end
        OP_SUB:  rs = R_SUM;
        OP_NEG:  begin rs = R_SUM; ax = '0; end
        OP_ABS:  begin rs = R_SUM; ax = '0; neg = e.a[15]; end
        OP_EQ:   begin rs = R_CMP; c_eq = 1'b1; end
        OP_NE:   begin rs = R_CMP; c_eq = 1'b1; c_inv = 1'b1; end
        OP_LTS:  begin rs = R_CMP; c_lt = 1'b1; end
        OP_GES:  begin rs = R_CMP; c_lt = 1'b1; c_inv = 1'b1; end
        OP_LES:  begin rs = R_CMP; c_eq = 1'b1; c_lt = 1'b1; end
        OP_GTS:  begin rs = R_CMP; c_eq = 1'b1; c_lt = 1'b1; c_inv = 1'b1; end
        OP_LTU:  begin rs = R_CMP; c_lt = 1'b1; sgnd = 1'b0; end
        OP_GEU:  begin rs = R_CMP; c_lt = 1'b1; c_inv = 1'b1; sgnd = 1'b0; end
        OP_MINS: rs = R_MIN;
        OP_MAXS: rs = R_MAX;
        OP_SHL, OP_SHR, OP_SAR, OP_SHLI, OP_SHRI, OP_SARI: rs = R_SHF;
        OP_AND:   msc = e.b & e.a;
        OP_OR:    msc = e.b | e.a;
        OP_XOR:   msc = e.b ^ e.a;
        OP_INV:   msc = ~e.a;
        OP_LNOT:  msc = {15'b0, e.a == 16'd0};
        OP_SGN:   msc = e.a == 16'd0 ? 16'd0 : e.a[15] ? 16'hFFFF : 16'd1;
        OP_SXT8:  msc = {{8{e.a[7]}}, e.a[7:0]};
        OP_SWAPB: msc = {e.a[7:0], e.a[15:8]};
        OP_SWAP, OP_OVER: msc = e.b;
        OP_SIN8:  msc = e.a[7] ? -{9'b0, sq} : {9'b0, sq};
        OP_RND:   msc = rnd16;
        OP_TID:   msc = {11'b0, e.t};
        OP_NOW:   msc = now;
        default: ;
      endcase
    // shifter: left shifts go through the right shifter with the bits in reverse order
    shl  = e.ir[13:8] == OP_SHL || e.ir[13:8] == OP_SHLI;
    sar  = e.ir[13:8] == OP_SAR || e.ir[13:8] == OP_SARI;
    sh_in = (e.ir[13:8] == OP_SHLI || e.ir[13:8] == OP_SHRI || e.ir[13:8] == OP_SARI) ? e.a : e.b;
    sh_n  = (e.ir[13:8] == OP_SHLI || e.ir[13:8] == OP_SHRI || e.ir[13:8] == OP_SARI) ? e.ir[3:0] : e.a[3:0];
    for (int i = 0; i < 16; i++) sh_v[i] = shl ? sh_in[15-i] : sh_in[i];
    sh_o = 16'($signed({sar && sh_in[15], sh_v}) >>> sh_n);
  end
  always_ff @(posedge clk) begin
    sum6   <= {sgnd && ax[15], ax} + ({sgnd && ay[15], ay} ^ {17{neg}}) + 17'(neg);
    eq6    <= ax == ay;
    msc6   <= msc;
    rs6    <= rs;
    c_eq6  <= c_eq;
    c_lt6  <= c_lt;
    c_inv6 <= c_inv;
    for (int i = 0; i < 16; i++) shf6[i] <= shl ? sh_o[15-i] : sh_o[i];
  end

  // ----------------------------------------------------- results join, r[i] = stage i
  logic [15:0] r [7:S_WB];
  logic [4:0]  from_bus;                    // bus.re, delayed
  logic [15:0] x9;
  assign x_addr = e.a[11:0];
  logic [22:9] op_div, op_mod, op_hash, op_noise;
  always_ff @(posedge clk) begin
    case (rs6)
      R_SUM:   r[7] <= sum6[15:0];
      R_CMP:   r[7] <= {15'b0, ((c_eq6 && eq6) || (c_lt6 && sum6[16])) ^ c_inv6};
      R_MIN:   r[7] <= sum6[16] ? p[6].b : p[6].a;
      R_MAX:   r[7] <= sum6[16] ? p[6].a : p[6].b;
      R_SHF:   r[7] <= shf6;
      default: r[7] <= msc6;
    endcase
    r[8] <= r[7];
    if (is_mop(p[7].ir, MOP_TLS))   r[8] <= tls_q;                              // only LDL uses it
    if (is_alu(p[7].ir, OP_TLIVE))  r[8] <= {15'b0, st[p[7].a[4:0]] != HALTED}; // later than any request of this thread
    r[9] <= r[8];
    if (is_alu(p[8].ir, OP_LDC))    r[9] <= p[8].a[14:12] == 3'd7 ? dram_q : ldc_q[15:0];
    if (is_mop(p[8].ir, MOP_LDG) || is_mop(p[8].ir, MOP_LDX) || is_alu(p[8].ir, OP_LDE)) r[9] <= dram_q;
    if (is_alu(p[8].ir, OP_MUL) || is_alu(p[8].ir, OP_MULI))  r[9] <= mp[15:0];
    if (is_alu(p[8].ir, OP_MULQ8))                            r[9] <= mp[23:8];
    if (is_alu(p[8].ir, OP_MULH) || is_alu(p[8].ir, OP_RNDN)) r[9] <= mp[31:16];
    from_bus <= {from_bus[3:0], bus.re};
    x9    <= x_data;
    r[10] <= is_alu(p[9].ir, OP_LDC) && p[9].a[14:12] == 3'd6 ? x9 : r[9];
    r[11] <= from_bus[3] ? bus_rdata : r[10];
    for (int i = 12; i <= S_WB; i++) r[i] <= r[i-1];
    op_div   <= {op_div[21:9],   is_alu(p[8].ir, OP_DIVU)};
    op_mod   <= {op_mod[21:9],   is_alu(p[8].ir, OP_MODU)};
    op_hash  <= {op_hash[21:9],  is_alu(p[8].ir, OP_HASH)};
    op_noise <= {op_noise[21:9], is_alu(p[8].ir, OP_NOISE)};
    if (op_div[22])   r[23] <= quo;
    if (op_mod[22])   r[23] <= rem;
    if (op_hash[22])  r[23] <= hash_q;
    if (op_noise[22]) r[23] <= {8'b0, noise_q};
  end

  // --------------------------- SPAWN, KILL and the core lock, all decided in stage 6
  logic       spawn, kill, rq_no, lk_want, lk_give, lk_no, lk_drop;
  logic [2:0] lk_n;                          // nesting depth, 0 = free
  logic [4:0] lk_t;                          // owner
  assign spawn   = vld[6] && is_alu(p[6].ir, OP_SPAWN);
  assign kill    = vld[6] && is_alu(p[6].ir, OP_KILL);
  assign rq_no   = (spawn || kill) && rq_v;
  assign lk_want = vld[6] && is_alu(p[6].ir, OP_LOCK);
  assign lk_give = vld[6] && is_alu(p[6].ir, OP_UNLK);
  assign lk_no   = lk_want && lk_n != 3'd0 && lk_t != p[6].t;

  // ------------------------------------------- what to write back, decoded in stage 12
  typedef enum logic [1:0] {T_RES, T_A, T_B, T_C} tsel_t;
  typedef struct packed {
    logic [4:0]  t;
    logic [14:0] pc;
    logic [4:0]  dsp, rsp;
    logic [1:0]  st;
    logic        spill, push_ra, sleep, dbg;
    logic [3:0]  spill_at, ra_at;
    logic [15:0] a, keep, wake;
    logic [14:0] ret;
    logic        res;                        // new TOS is the result, not `keep`
  } wb_t_t;
  wb_t_t      w [13:S_WB];
  wb_t_t      wn;
  ins_t       d;
  tsel_t      ts;
  logic [1:0] pops, pushes;
  assign d = p[12];
  always_comb begin
    pops   = 2'd0;
    pushes = 2'd0;
    ts     = T_RES;
    wn     = '0;
    wn.t   = d.t;
    wn.pc  = d.pc + 15'd1;
    wn.ret = d.pc + 15'd1;
    wn.rsp = d.rsp;
    wn.st  = RUNNING;
    wn.a   = d.a;
    wn.wake = now + (($signed(d.a) < 16'sd1) ? 16'd1 : d.a);
    wn.ra_at = d.rsp[3:0];
    case (d.ir[17:16])
      2'b00: pushes = 2'd1;
      2'b01:
        case (d.ir[15:13])
          MOP_LDG: pushes = 2'd1;
          MOP_STG: pops = 2'd1;
          MOP_STX: pops = 2'd2;
          MOP_TLS:
            case (d.ir[12:10])
              TLS_LDL: pushes = 2'd1;
              TLS_STL: pops = 2'd1;
              default: ts = T_A;                                   // TEE, INCL, SETL, CLRG, ONEG
            endcase
          default: begin pops = 2'd1; pushes = 2'd1; end           // LDX ADDI ANDI CMPI
        endcase
      2'b10:
        if (d.ir[15]) begin                                        // JZ, JNZ
          pops = 2'd1;
          if ((d.a == 16'd0) ^ d.ir[14]) wn.pc = {d.pc[14], d.ir[13:0]};     // within the same 16K words
        end else begin
          ts    = T_A;
          wn.pc = d.ir[14:0];
        end
      default:
        if (!d.ir[15]) begin                                       // CALL
          ts         = T_A;
          wn.pc      = d.ir[14:0];
          wn.rsp     = d.rsp + 5'd1;
          wn.push_ra = 1'b1;
        end else begin
          case (d.ir[13:8])
            OP_NOP, OP_HALT, OP_LOCK, OP_UNLK: ts = T_A;
            OP_DROP, OP_WAIT, OP_KILL, OP_DBG, OP_CALLI: pops = 2'd1;
            OP_STE, OP_SPAWN: pops = 2'd2;
            OP_RND, OP_TID, OP_NOW: pushes = 2'd1;
            OP_DUP:  begin pops = 2'd1; pushes = 2'd2; end
            OP_SWAP: begin pops = 2'd2; pushes = 2'd2; end
            OP_OVER: begin pops = 2'd2; pushes = 2'd3; end
            OP_NEG, OP_INV, OP_LNOT, OP_ABS, OP_SGN, OP_SXT8, OP_SWAPB, OP_SHLI, OP_SHRI, OP_SARI, OP_MULI,
            OP_LDC, OP_LDE, OP_RNDN, OP_SIN8, OP_TLIVE: begin pops = 2'd1; pushes = 2'd1; end
            default: begin pops = 2'd2; pushes = 2'd1; end         // two operands, one result
          endcase
          if (d.ir[14]) begin                                      // return
            if (d.rsp == 5'd0) wn.st = HALTED;
            wn.pc  = d.ra;
            wn.rsp = d.rsp - 5'd1;
          end
          if (d.ir[13:8] == OP_CALLI) begin
            wn.st = RUNNING;
            wn.pc = d.a[14:0];
            wn.rsp = d.ir[14] ? d.rsp : d.rsp + 5'd1;              // with bit 14: a jump
            wn.push_ra = !d.ir[14];
          end
          if (d.ir[13:8] == OP_WAIT && wn.st != HALTED) begin
            wn.st    = SLEEPING;
            wn.sleep = 1'b1;
          end
          if (d.ir[13:8] == OP_HALT) wn.st = HALTED;
          wn.dbg = d.ir[13:8] == OP_DBG;
        end
    endcase
    if (pops == 2'd1 && pushes == 2'd0) ts = T_B;
    if (pops == 2'd2 && pushes == 2'd0) ts = T_C;
    wn.dsp      = d.dsp - {3'b0, pops} + {3'b0, pushes};
    wn.spill    = pushes > pops || (d.ir[17:15] == 3'b111 && d.ir[13:8] == OP_SWAP);
    wn.spill_at = pushes > pops ? 4'(d.dsp - 5'd1) : 4'(d.dsp - 5'd2);
    if (req[12]) begin                                             // start state of a spawned thread
      ts     = T_A;
      wn.pc  = d.pc;
      wn.dsp = d.dsp;
      wn.rsp = d.rsp;
    end
    wn.res  = ts == T_RES;
    wn.keep = ts == T_A ? d.a : ts == T_B ? d.b : d.c;
  end

  // -------------------------------------------------------------------- write back
  wb_t_t z;
  logic  done;
  assign z       = w[S_WB];
  assign done    = vld[S_WB] && !rep[S_WB];
  assign wb_t    = z.t;
  assign ctx_we  = done || req[S_WB];
  assign ctx_d   = {z.pc, z.res ? r[S_WB] : z.keep, z.dsp, z.rsp};
  assign wake_we = done && z.sleep;
  assign wake_d  = z.wake;
  assign ds_we   = done && z.spill;
  assign ds_wa   = {z.t, z.spill_at};
  assign ds_wd   = z.a;
  assign rs_we   = done && z.push_ra;
  assign rs_wa   = {z.t, z.ra_at};
  assign rs_wd   = z.ret;
  assign lk_drop = (done && z.st == HALTED && z.t == lk_t) || (apply && rq_t == lk_t);

  always_ff @(posedge clk) begin
    slot <= slot + 1'b1;
    if (tick) now <= now + 1'b1;
    w[13] <= wn;
    for (int i = 14; i <= S_WB; i++) w[i] <= w[i-1];
    rep[7] <= no_div || rq_no || lk_no;
    for (int i = 8; i <= S_WB; i++) rep[i] <= rep[i-1];
    if (lk_drop) lk_n <= 3'd0;
    if (lk_want && !lk_no) begin
      lk_n <= lk_n + 1'b1;
      lk_t <= p[6].t;
    end
    if (lk_give && lk_n != 3'd0 && lk_t == p[6].t) lk_n <= lk_n - 1'b1;
    if (vld[S_WB]) st[z.t] <= rep[S_WB] ? RUNNING : z.st;
    if (apply) begin
      rq_v     <= 1'b0;
      rq_boot  <= 1'b0;
      st[slot] <= rq_kill ? HALTED : RUNNING;
    end
    if ((spawn || kill) && !rq_no) begin
      rq_v    <= 1'b1;
      rq_kill <= kill;
      rq_t    <= p[6].a[4:0];
      rq_arg  <= p[6].a[15:5];
      rq_pc   <= p[6].b[14:0];
    end
    dbg_valid <= done && z.dbg;
    dbg_tid   <= z.t;
    dbg_data  <= z.a;
    if (rst) begin
      slot      <= '0;
      now       <= '0;
      lk_n      <= '0;
      dbg_valid <= 1'b0;
      for (int i = 0; i < 32; i++) st[i] <= HALTED;
      rq_v      <= 1'b1;                                          // thread 0 starts at address 0
      rq_boot   <= 1'b1;
      rq_kill   <= 1'b0;
      rq_t      <= '0;
      rq_arg    <= '0;
      rq_pc     <= '0;
    end
  end

  always_comb for (int i = 0; i < 32; i++) live[i] = st[i] != HALTED;
  logic any;
  always_comb begin
    any = rq_v;
    for (int i = 0; i < 32; i++) any = any || st[i] == RUNNING;
  end
  always_ff @(posedge clk) idle <= !any && !rst;

`ifndef SYNTHESIS
  always_ff @(posedge clk) if (!rst) begin
    if (vld[1] && int'(f[1].pc) >= CODE_K * 1024) begin $display("CLAW fetch beyond the code, thread %0d pc %h", f[1].t, f[1].pc); $fatal; end
    if (done && z.dsp > 5'd16) begin $display("CLAW data stack over- or underflow, thread %0d before pc %h", z.t, z.ret); $fatal; end
    if (done && z.st != HALTED && z.rsp > 5'd16) begin $display("CLAW return stack overflow, thread %0d before pc %h", z.t, z.ret); $fatal; end
    if (lk_want && !lk_no && lk_n == 3'd7) begin $display("CLAW lock nested too deeply, thread %0d", p[6].t); $fatal; end
    if (lk_give && (lk_n == 3'd0 || lk_t != p[6].t)) begin $display("CLAW lock given back by thread %0d, which does not hold it", p[6].t); $fatal; end
  end
`endif

  wire unused_core = &{1'b0, rng[30:0], lfsr[31:24], lfsr[7:0], ldc_q[17:16], mp[33:32], from_bus[4], late[14:0], mem_a[15:12], e.pc, e.c, e.ra, e.dsp, e.rsp};
endmodule
