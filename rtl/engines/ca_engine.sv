// Falling-sand automaton: 160 x 96 cells of 16 materials in four memory banks, so that a 2 x 2 block is
// read, transformed and written back every clock. HARDWARE.md section 10; tb/ref/sand.py is the reference model.
//
// Generations, brush commands and single-cell reads all use the same pipeline:
//   1 address   2 (RAM)   3 collect the four cells   4 reactions or brush   5 gravity   6 sliding   7 write
module ca_engine
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        start,
  input  logic        freeze,
  output logic        busy,
  input  logic [15:0] tick_cnt,
  input  logic [31:0] rng,
  input  logic        draw,      // start of a draw pass
  output logic        draw_busy,
  output plot_t       plot
);
  localparam logic [3:0] E = 4'(CM_EMPTY), WALL = 4'(CM_WALL), SAND = 4'(CM_SAND), WATER = 4'(CM_WATER), OIL = 4'(CM_OIL), LAVA = 4'(CM_LAVA),
                         FIRE = 4'(CM_FIRE), SMOKE = 4'(CM_SMOKE), STEAM = 4'(CM_STEAM), PLANT = 4'(CM_PLANT), WOOD = 4'(CM_WOOD), ICE = 4'(CM_ICE),
                         ACID = 4'(CM_ACID), POWDER = 4'(CM_POWDER), SEED = 4'(CM_SEED), SPRING = 4'(CM_SPRING);
  localparam logic [2:0] OP_FILL = 3'd1, OP_READ = 3'd2, OP_CLEAR = 3'd3, OP_BRUSH = 3'd4;

  // ------------------------------------------------------------------- registers
  typedef struct packed {
    logic [2:0] op;
    logic [7:0] x;
    logic [6:0] y;
    logic [7:0] w, h;
    logic [7:0] prob;
    logic       only;                      // only onto empty cells
    logic [3:0] mat;
  } cmd_t;

  logic               hit;
  logic [4:0]         ba, ra1;
  logic               re1;
  logic [3:0]         gens, sel;
  logic               rule, show;
  logic signed [11:0] org_x, org_y;
  logic [7:0]         rx, rw, rh;
  logic [6:0]         ry;
  logic [15:0]        rmat, rq;
  logic [3:0]         val;
  logic [13:0]        count;
  logic               cmd_wr, cmd_rd, cmd_none, cmd_full, cmd_act;
  logic [4:0]         cmd_wp, cmd_rp;
  cmd_t               cmd_in, cmd_q, cmd;
  logic [15:0]        mc_q, mc_r;
  logic [3:0]         mc_a;
  assign hit      = bus.addr[15:5] == B_CA[15:5];
  assign ba       = bus.addr[4:0];
  assign cmd_wr   = bus.we && bus.addr == A_CACMD && !cmd_full;
  assign cmd_in   = {bus.wdata[2:0], rx, ry, rw, rh, rmat[15:8], rmat[4], rmat[3:0]};
  assign cmd_none = cmd_wp == cmd_rp;
  assign cmd_full = cmd_wp == {!cmd_rp[4], cmd_rp[3:0]};
  lutram #(.W($bits(cmd_t)), .D(16)) u_q (.clk, .we(cmd_wr), .waddr(cmd_wp[3:0]), .wdata(cmd_in), .raddr(cmd_rp[3:0]), .rdata(cmd_q));
  lutram #(.W(16), .D(16)) u_mc  (.clk, .we(bus.we && hit && ba[4]), .waddr(ba[3:0]), .wdata(bus.wdata), .raddr(mc_a), .rdata(mc_q));
  lutram #(.W(16), .D(16)) u_mcr (.clk, .we(bus.we && hit && ba[4]), .waddr(ba[3:0]), .wdata(bus.wdata), .raddr(ra1[3:0]), .rdata(mc_r));

  always_ff @(posedge clk) begin
    ra1 <= ba;
    re1 <= bus.re && hit && !rst;
    rq  <= '0;
    if (re1)
      case (ra1)
        5'h00: rq <= {10'b0, show, rule, gens};
        5'h01: rq <= 16'(org_x);
        5'h02: rq <= 16'(org_y);
        5'h03: rq <= {8'b0, rx};
        5'h04: rq <= {9'b0, ry};
        5'h05: rq <= {8'b0, rw};
        5'h06: rq <= {8'b0, rh};
        5'h07: rq <= rmat;
        5'h09: rq <= {12'b0, val};
        5'h0A: rq <= {14'b0, cmd_full, !cmd_none || cmd_act};
        5'h0B: rq <= {12'b0, sel};
        5'h0C: rq <= {2'b0, count};
        default: if (ra1[4]) rq <= mc_r;
      endcase
    rdata <= rq;
    if (cmd_wr) cmd_wp <= cmd_wp + 1'b1;
    if (cmd_rd) cmd_rp <= cmd_rp + 1'b1;
    if (bus.we && hit)
      case (ba)
        5'h00: {show, rule, gens} <= bus.wdata[5:0];
        5'h01: org_x <= bus.wdata[11:0];
        5'h02: org_y <= bus.wdata[11:0];
        5'h03: rx    <= bus.wdata[7:0];
        5'h04: ry    <= bus.wdata[6:0];
        5'h05: rw    <= bus.wdata[7:0];
        5'h06: rh    <= bus.wdata[7:0];
        5'h07: rmat  <= bus.wdata;
        5'h0B: sel   <= bus.wdata[3:0];
        default: ;
      endcase
    if (rst) begin
      {show, rule, gens} <= '0;
      org_x  <= '0;
      org_y  <= '0;
      rx     <= '0;
      ry     <= '0;
      rw     <= 8'd1;
      rh     <= 8'd1;
      rmat   <= '0;
      sel    <= '0;
      cmd_wp <= '0;
      cmd_rp <= '0;
    end
  end

  // ------------------------------------------------------------------ the passes
  typedef enum logic [2:0] {S_IDLE, S_BOX, S_CLIP, S_RUN, S_DRAIN, S_NEXT} state_t;
  typedef enum logic [1:0] {P_GEN, P_CMD, P_DRAW} pass_t;
  state_t            state;
  pass_t             pass;
  logic              want_gen, want_draw;
  logic [3:0]        left;                 // generations still to run in this tick
  logic [1:0]        phase;                // walks the block grid through its four positions
  logic              ox, oy;
  logic [6:0]        c, c_first, c_last;   // block column 0..80 and row 0..48
  logic [5:0]        r, r_last;
  logic [1:0]        k;                    // cell of the block, draw pass only
  logic              go;                   // a block enters the pipeline
  logic signed [9:0] bx0, bx1, by0, by1;   // region of a command, last cell included
  logic [2:0]        drain;
  logic [2:0]        sum;
  logic [13:0]       acc;
  assign go     = state == S_RUN;
  assign cmd_rd = state == S_IDLE && !want_draw && !cmd_none;

  always_ff @(posedge clk) begin
    if (start && !freeze && gens != 4'd0) begin
      want_gen <= 1'b1;
      busy     <= 1'b1;
    end
    if (draw) begin
      draw_busy <= 1'b1;
      want_draw <= 1'b1;
    end
    acc <= acc + 14'(sum);
    case (state)
      S_IDLE: begin
        k       <= '0;
        c       <= '0;
        r       <= '0;
        c_first <= '0;
        c_last  <= 7'd79;
        r_last  <= 6'd47;
        ox      <= 1'b0;
        oy      <= 1'b0;
        acc     <= '0;
        left    <= gens;
        if (want_draw) begin
          pass <= P_DRAW;
          if (show) state <= S_RUN;
          else state <= S_NEXT;
        end else if (!cmd_none) begin
          pass    <= P_CMD;
          cmd     <= cmd_q;
          cmd_act <= 1'b1;
          state   <= S_BOX;
        end else if (want_gen) begin
          pass  <= P_GEN;
          state <= S_NEXT;
          if (gens != 4'd0) begin
            state  <= S_RUN;
            ox     <= rule ? phase[0] : ^phase;
            oy     <= phase[0];
            c_last <= 7'd79 + 7'(rule ? phase[0] : ^phase);
            r_last <= 6'd47 + 6'(phase[0]);
          end
        end
      end

      // ---- the box around the cells of a command
      S_BOX: begin
        bx0   <= $signed({2'b0, cmd.x});
        by0   <= $signed({3'b0, cmd.y});
        bx1   <= $signed({2'b0, cmd.x});
        by1   <= $signed({3'b0, cmd.y});
        state <= S_CLIP;
        case (cmd.op)
          OP_FILL: begin
            bx1 <= $signed({2'b0, cmd.x}) + $signed({2'b0, cmd.w}) - 10'sd1;
            by1 <= $signed({3'b0, cmd.y}) + $signed({2'b0, cmd.h}) - 10'sd1;
          end
          OP_READ: ;
          OP_CLEAR: begin
            bx0      <= '0;
            by0      <= '0;
            bx1      <= 10'sd159;
            by1      <= 10'sd95;
            cmd.mat  <= E;
            cmd.only <= 1'b0;
            cmd.prob <= 8'hFF;
          end
          OP_BRUSH: begin                                    // radius at most 31
            bx0 <= $signed({2'b0, cmd.x}) - $signed({5'b0, cmd.w[4:0]});
            by0 <= $signed({3'b0, cmd.y}) - $signed({5'b0, cmd.w[4:0]});
            bx1 <= $signed({2'b0, cmd.x}) + $signed({5'b0, cmd.w[4:0]});
            by1 <= $signed({3'b0, cmd.y}) + $signed({5'b0, cmd.w[4:0]});
          end
          default: state <= S_NEXT;
        endcase
      end
      S_CLIP: begin
        c       <= bx0 < 10'sd0 ? 7'd0 : bx0[7:1];
        c_first <= bx0 < 10'sd0 ? 7'd0 : bx0[7:1];
        r       <= by0 < 10'sd0 ? 6'd0 : by0[6:1];
        c_last  <= bx1 > 10'sd159 ? 7'd79 : bx1[7:1];
        r_last  <= by1 > 10'sd95 ? 6'd47 : by1[6:1];
        if (bx0 > 10'sd159 || by0 > 10'sd95 || bx1 < bx0 || by1 < by0) state <= S_NEXT;
        else state <= S_RUN;
      end

      // ---- one block per clock, or one cell per clock while drawing
      S_RUN: begin
        drain <= '1;
        if (pass == P_DRAW) k <= k + 1'b1;
        if (pass != P_DRAW || k == 2'd3) begin
          c <= c + 1'b1;
          if (c == c_last) begin
            c <= c_first;
            r <= r + 1'b1;
            if (r == r_last) state <= S_DRAIN;
          end
        end
      end
      S_DRAIN: begin
        drain <= drain - 1'b1;
        if (drain == 3'd0) state <= S_NEXT;
      end
      S_NEXT: begin
        state <= S_IDLE;
        case (pass)
          P_DRAW: begin
            if (show) count <= acc;
            draw_busy <= 1'b0;
            want_draw <= 1'b0;
          end
          P_CMD: cmd_act <= 1'b0;
          default:
            if (left == 4'd0) begin
              want_gen <= 1'b0;
              busy     <= 1'b0;
            end else begin                                   // the next generation, without going back to idle
              count <= acc;
              acc   <= '0;
              phase <= phase + 1'b1;
              left  <= left - 1'b1;
              if (left == 4'd1) begin
                want_gen <= 1'b0;
                busy     <= 1'b0;
              end else begin
                state  <= S_RUN;
                c      <= '0;
                r      <= '0;
                ox     <= rule ? !phase[0] : ^(phase + 2'd1);
                oy     <= !phase[0];
                c_last <= 7'd79 + 7'(rule ? !phase[0] : ^(phase + 2'd1));
                r_last <= 6'd47 + 6'(!phase[0]);
              end
            end
        endcase
      end
      default: state <= S_IDLE;
    endcase
    if (rst) begin
      state     <= S_IDLE;
      busy      <= 1'b0;
      draw_busy <= 1'b0;
      want_gen  <= 1'b0;
      want_draw <= 1'b0;
      cmd_act   <= 1'b0;
      phase     <= '0;
      count     <= '0;
    end
  end

  // ------------------------------------------------- pipeline: addresses and RAM
  // Bank {y[0], x[0]}. A block that starts on an odd column has its left cell in the previous column pair.
  logic [6:0]        col [0:1];
  logic [5:0]        row [0:1];
  logic              cin [0:1], rin [0:1]; // inside the grid
  logic [11:0]       adr [0:3], adr2 [0:3], adr3 [0:3], adr4 [0:3], adr5 [0:3], adr6 [0:3], adr7 [0:3];
  logic [3:0]        q [0:3];
  logic [3:0]        in1, in2, in3, in4, in5, in6, in7;      // by bank
  logic              v2, v3, v4, v5, v6, v7;
  logic              d2, d3;               // the same for the draw pass
  logic [3:0]        p_cell;
  logic [3:0]        wd [0:3];
  assign col[0] = c;
  assign col[1] = c - 7'(ox);
  assign row[0] = r;
  assign row[1] = r - 6'(oy);
  assign cin[0] = c != 7'd80;
  assign cin[1] = !(ox && c == 7'd0);
  assign rin[0] = r != 6'd48;
  assign rin[1] = !(oy && r == 6'd0);
  generate
    for (genvar b = 0; b < 4; b++) begin : g_bank
      assign adr[b] = {row[b / 2], 6'b0} + {2'b0, row[b / 2], 4'b0} + {5'b0, col[b % 2]};
      assign in1[b] = cin[b % 2] && rin[b / 2];
      ram_sdp #(.W(4), .D(4096), .LAT(2)) u_ram (.clk, .we(v7 && in7[b]), .waddr(adr7[b]), .wdata(wd[b]), .raddr(adr[b]), .rdata(q[b]));
      always_ff @(posedge clk) begin
        adr2[b] <= adr[b];
        adr3[b] <= adr2[b];
        adr4[b] <= adr3[b];
        adr5[b] <= adr4[b];
        adr6[b] <= adr5[b];
        adr7[b] <= adr6[b];
      end
    end
  endgenerate

  // ------------------------------------------------- which cells a command changes
  function automatic logic [9:0] square(input logic [4:0] n);
    square = 10'(n) * 10'(n);
  endfunction
  logic signed [9:0] cx [0:1], cy [0:1];   // cell coordinates of the even and odd column and row (commands use offset 0)
  logic signed [9:0] ddx [0:1], ddy [0:1];
  logic              ix [0:1], iy [0:1];
  logic [9:0]        sqx [0:1], sqy [0:1], sqr;
  logic [3:0]        m3, m4;
  always_comb
    for (int i = 0; i < 2; i++) begin
      cx[i]  = {2'b0, c, 1'(i)};
      cy[i]  = {3'b0, r, 1'(i)};
      ddx[i] = cx[i] - $signed({2'b0, cmd.x});
      ddy[i] = cy[i] - $signed({3'b0, cmd.y});
    end
  always_ff @(posedge clk) begin
    for (int i = 0; i < 2; i++) begin
      ix[i]  <= cx[i] >= bx0 && cx[i] <= bx1;
      iy[i]  <= cy[i] >= by0 && cy[i] <= by1;
      sqx[i] <= square(ddx[i][9] ? 5'(-ddx[i]) : ddx[i][4:0]);
      sqy[i] <= square(ddy[i][9] ? 5'(-ddy[i]) : ddy[i][4:0]);
    end
    sqr <= square(cmd.w[4:0]);
    for (int b = 0; b < 4; b++)
      m3[b] <= ix[b % 2] && iy[b / 2] && (cmd.op != OP_BRUSH || {1'b0, sqx[b % 2]} + {1'b0, sqy[b / 2]} <= {1'b0, sqr});
    m4 <= m3;
  end

  // -------------------------------------------------------------- the block itself
  function automatic logic [4:0] dens(input logic [3:0] m);                 // {can move, density}
    case (m)
      SMOKE, STEAM, FIRE: dens = {1'b1, 4'd0};
      E:       dens = {1'b1, 4'd1};
      OIL:     dens = {1'b1, 4'd2};
      WATER:   dens = {1'b1, 4'd3};
      ACID:    dens = {1'b1, 4'd4};
      LAVA:    dens = {1'b1, 4'd5};
      SEED:    dens = {1'b1, 4'd6};
      POWDER:  dens = {1'b1, 4'd7};
      SAND:    dens = {1'b1, 4'd8};
      default: dens = {1'b0, 4'd0};
    endcase
  endfunction
  function automatic logic liquid(input logic [3:0] m);
    liquid = m == OIL || m == WATER || m == ACID || m == LAVA;
  endfunction
  function automatic logic gas(input logic [3:0] m);
    gas = m == SMOKE || m == STEAM || m == FIRE;
  endfunction
  function automatic logic sinks(input logic [3:0] u, input logic [3:0] l, input logic calm);   // u would rather be where l is
    logic [4:0] du, dl;
    du    = dens(u);
    dl    = dens(l);
    sinks = du[4] && dl[4] && du[3:0] > dl[3:0] && (calm || (u != FIRE && l != FIRE));
  endfunction
  function automatic logic [11:0] react(input logic [3:0] a, input logic [3:0] b);              // {known, new a, new b, odds 1 : 2^n}
    react = '0;
    case (a)
      FIRE:
        case (b)
          PLANT:       react = {1'b1, FIRE, FIRE, 3'd1};
          WOOD:        react = {1'b1, FIRE, FIRE, 3'd2};
          OIL, POWDER: react = {1'b1, FIRE, FIRE, 3'd0};
          WATER:       react = {1'b1, E, STEAM, 3'd0};
          ICE:         react = {1'b1, WATER, E, 3'd1};
          E:           react = {1'b1, SMOKE, E, 3'd4};
          default: ;
        endcase
      LAVA:
        case (b)
          WATER:       react = {1'b1, WALL, STEAM, 3'd0};
          ICE:         react = {1'b1, WALL, WATER, 3'd0};
          SAND:        react = {1'b1, LAVA, WALL, 3'd6};
          PLANT, WOOD, OIL, POWDER: react = {1'b1, LAVA, FIRE, 3'd1};
          default: ;
        endcase
      WATER:
        case (b)
          PLANT:       react = {1'b1, PLANT, PLANT, 3'd4};
          SEED:        react = {1'b1, PLANT, WATER, 3'd3};
          ICE:         react = {1'b1, ICE, ICE, 3'd7};
          default: ;
        endcase
      ACID:
        case (b)
          E, ACID: ;
          WATER:       react = {1'b1, WATER, WATER, 3'd4};
          default:     react = {1'b1, E, E, 3'd2};
        endcase
      SPRING:
        if (b == E)    react = {1'b1, SPRING, WATER, 3'd2};
      SMOKE:
        if (b == E)    react = {1'b1, E, E, 3'd5};
      STEAM:
        if (b == E)    react = {1'b1, E, E, 3'd6};
        else if (b == WALL) react = {1'b1, WATER, WALL, 3'd6};
      default: ;
    endcase
  endfunction

  // Cells inside the pipeline: 0 upper left, 1 upper right, 2 lower left, 3 lower right
  logic [3:0]  s4 [0:3], s5 [0:3], s6 [0:3], n4 [0:3], n5 [0:3], n6 [0:3];
  logic [3:0]  o4;                          // outside the grid
  logic        moved6;
  logic        quiet5, quiet6;              // no fire in the block, or its coin fell right
  logic [1:0]  ia, ib;
  logic [11:0] ab, ba_r;
  logic [6:0]  odds;
  logic        lucky;
  logic [2:0]  alive;
  logic        anywall;
  logic [1:0]  swap;
  always_comb begin                         // step 1
    case (rng[1:0])
      2'd0:    {ia, ib} = {2'd0, 2'd1};
      2'd1:    {ia, ib} = {2'd2, 2'd3};
      2'd2:    {ia, ib} = {2'd0, 2'd2};
      default: {ia, ib} = {2'd1, 2'd3};
    endcase
    ab    = react(s4[ia], s4[ib]);
    ba_r  = react(s4[ib], s4[ia]);
    odds  = ~(7'h7F << (ab[11] ? ab[2:0] : ba_r[2:0]));
    lucky = (rng[8:2] & odds) == 7'd0 && !((s4[ia] == ACID || s4[ib] == ACID) && (o4[ia] || o4[ib]));
    alive   = '0;
    anywall = 1'b0;
    for (int i = 0; i < 4; i++) begin
      alive   = alive + 3'(s4[i] != E && s4[i] != WALL);
      anywall = anywall || s4[i] == WALL;
    end
    swap = (s4[0] == E) == (s4[1] == E) ? 2'd2 : 2'd1;
    for (int i = 0; i < 4; i++) n4[i] = s4[i];
    if (pass == P_CMD) begin
      for (int i = 0; i < 4; i++)           // offset 0: cell i lies in bank i
        if (m4[i] && cmd.op != OP_READ && (!cmd.only || s4[i] == E) && (cmd.prob == 8'hFF || dice(rng, 2'(i)) < cmd.prob)) n4[i] = cmd.mat;
    end else if (rule) begin
      if (!anywall && alive == 3'd2)                       // two cells: they change places with the two gaps
        for (int i = 0; i < 4; i++) n4[i] = s4[2'(i) ^ swap];
      else if (!anywall && alive == (oy ? 3'd1 : 3'd3))    // half a turn
        for (int i = 0; i < 4; i++) n4[i] = s4[3 - i];
    end else if (lucky && ab[11]) begin
      n4[ia] = ab[10:7];
      n4[ib] = ab[6:3];
    end else if (lucky && ba_r[11]) begin
      n4[ib] = ba_r[10:7];
      n4[ia] = ba_r[6:3];
    end
  end
  function automatic logic [7:0] dice(input logic [31:0] v, input logic [1:0] i);
    case (i)
      2'd0:    dice = v[7:0];
      2'd1:    dice = v[15:8];
      2'd2:    dice = v[23:16];
      default: dice = v[31:24];
    endcase
  endfunction

  logic [1:0] fall;
  logic       plain;                        // nothing but the materials rule moves cells
  assign plain = pass == P_GEN && !rule;
  always_comb begin                         // step 2, two columns
    for (int i = 0; i < 4; i++) n5[i] = s5[i];
    for (int i = 0; i < 2; i++) begin
      fall[i] = plain && sinks(s5[i], s5[i + 2], quiet5) && !((s5[i] == LAVA || s5[i] == OIL || s5[i + 2] == LAVA || s5[i + 2] == OIL) && rng[12 + i]);
      if (fall[i]) begin
        n5[i]     = s5[i + 2];
        n5[i + 2] = s5[i];
      end
    end
  end

  logic [1:0] slide;
  logic [4:0] du [0:3];
  logic       level_lo, level_up;
  always_comb begin                         // step 3
    for (int i = 0; i < 4; i++) begin
      n6[i] = s6[i];
      du[i] = dens(s6[i]);
    end
    slide[0] = sinks(s6[0], s6[3], quiet6) && du[1][4] && rng[15];
    slide[1] = sinks(s6[1], s6[2], quiet6) && du[0][4] && rng[16];
    level_lo = du[2][4] && du[3][4] && du[2][3:0] != du[3][3:0] && liquid(du[2][3:0] > du[3][3:0] ? s6[2] : s6[3]) && (quiet6 || (s6[2] != FIRE && s6[3] != FIRE));
    level_up = du[0][4] && du[1][4] && du[0][3:0] != du[1][3:0] && gas(du[0][3:0] < du[1][3:0] ? s6[0] : s6[1]) && (quiet6 || (s6[0] != FIRE && s6[1] != FIRE));
    if (plain && !moved6) begin
      if (slide[0] && (!slide[1] || !rng[14])) begin
        n6[0] = s6[3];
        n6[3] = s6[0];
      end else if (slide[1]) begin
        n6[1] = s6[2];
        n6[2] = s6[1];
      end else if (level_lo) begin
        n6[2] = s6[3];
        n6[3] = s6[2];
      end else if (level_up) begin
        n6[0] = s6[1];
        n6[1] = s6[0];
      end
    end
  end

  always_comb begin                         // cells of the wanted material, counted as they are written or drawn
    sum = '0;
    if (pass == P_GEN)
      for (int i = 0; i < 4; i++) sum = sum + 3'(v7 && in7[i] && wd[i] == sel);
    if (pass == P_DRAW) sum = 3'(v4 && p_cell == sel);
  end

  logic [1:0] base;                         // bank of the upper left cell
  assign base = {oy, ox};
  always_ff @(posedge clk) begin
    v2  <= go && pass != P_DRAW;
    v3  <= v2;
    v4  <= pass == P_DRAW ? d3 : v3;
    v5  <= v4 && pass != P_DRAW;
    v6  <= v5;
    v7  <= v6;
    in2 <= in1;
    in3 <= in2;
    in4 <= in3;
    in5 <= in4;
    in6 <= in5;
    in7 <= in6;
    for (int i = 0; i < 4; i++) begin
      s4[i] <= in3[2'(i) ^ base] ? q[2'(i) ^ base] : WALL;
      o4[i] <= !in3[2'(i) ^ base];
      s5[i] <= n4[i];
      s6[i] <= n5[i];
      wd[2'(i) ^ base] <= n6[i];
    end
    quiet5 <= (n4[0] != FIRE && n4[1] != FIRE && n4[2] != FIRE && n4[3] != FIRE) || rng[11:9] == 3'd0;
    quiet6 <= quiet5;
    moved6 <= |fall;
    if (pass == P_CMD && cmd.op == OP_READ && v4 && |m4) val <= s4[{cmd.y[0], cmd.x[0]}];
    if (rst) begin
      {v2, v3, v4, v5, v6, v7} <= '0;
      val <= '0;
    end
  end

  // ---------------------------------------------------------------------- drawing
  logic [7:0]  x2, x3, x4;
  logic [6:0]  y2, y3, y4;
  logic [15:0] tex;
  logic        alt;
  assign mc_a = p_cell;
  assign tex  = hash8x({8'b0, x4}, {9'b0, y4});
  assign alt  = tex[0] ^ ((p_cell == FIRE || p_cell == LAVA) && tick_cnt[2]);
  always_ff @(posedge clk) begin
    d2     <= go && pass == P_DRAW;
    d3     <= d2;
    x2     <= {c, k[0]};
    y2     <= {r, k[1]};
    {x3, y3} <= {x2, y2};
    {x4, y4} <= {x3, y3};
    p_cell <= q[{y3[0], x3[0]}];
    plot   <= {v4 && pass == P_DRAW && p_cell != E, org_x + $signed({4'b0, x4}), org_y + $signed({5'b0, y4}), alt ? mc_q[11:6] : mc_q[5:0]};
    if (rst) begin
      {d2, d3}   <= '0;
      plot.valid <= 1'b0;
    end
  end
  wire unused_a = &{1'b0, mc_q[15:12], tick_cnt[15:3], tick_cnt[1:0], tex[15:1], rng[31:17], cmd.y, cmd.h};
endmodule
