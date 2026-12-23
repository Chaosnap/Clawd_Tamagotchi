// Artificial life: a few hundred small creatures with genomes that wander, school, follow lights, graze,
// breed and starve, on every map at once. HARDWARE.md section 9; tb/ref/life.py is the reference model.
`default_nettype none
module life_engine
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int N_LIFE = 384
) (
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        start,
  input  logic        freeze,
  output logic        busy,
  input  view_t       view,
  input  logic [15:0] tick_cnt,
  input  logic [31:0] rng,
  input  logic        draw,      // start of a draw pass
  output logic        draw_busy,
  output plot_t       plot
);
  localparam int SW = $clog2(N_LIFE);
  localparam logic [SW-1:0] LAST = SW'(N_LIFE - 1);

  typedef struct packed {
    logic [7:0]        energy;               // 0 = free slot
    logic [11:0]       gene;                 // {pattern, night owl, thrift, senses, speed, hue}
    logic [3:0]        map;
    logic [2:0]        sp;
    logic signed [7:0] vy, vx;               // 1/16 pixel per tick
    logic [13:0]       y;                    // 10.4 pixels
    logic [14:0]       x;                    // 11.4 pixels
  } crea_t;
  typedef struct packed {
    logic [7:0]  count;
    logic [3:0]  map;
    logic [2:0]  sp;
    logic [10:0] x;
    logic [9:0]  y;
    logic        any;                        // random genome
    logic [11:0] gene;
  } spawn_t;

  // -------------------------------------------------------------- bus registers
  logic        b_hit, h_hit, v_hit;
  logic [6:0]  ba;
  assign b_hit = bus.addr[15:7] == B_LIFE[15:7];
  assign v_hit = bus.addr[15:10] == B_VEG[15:10];
  assign h_hit = b_hit && bus.addr[6:3] == 4'hD;                       // HUETAB 0x1968..0x196F
  assign ba    = bus.addr[6:0];

  // species and attractors, 0x1900..0x194F: one copy for the engine, one for the bus
  logic [6:0]  sa, ra1;
  logic [15:0] sq, sr;
  logic        s_we;
  assign s_we = bus.we && b_hit && (!ba[6] || ba[5:4] == 2'd0);
  lutram #(.W(16), .D(128)) u_sp  (.clk, .we(s_we), .waddr(ba), .wdata(bus.wdata), .raddr(sa), .rdata(sq));
  lutram #(.W(16), .D(128)) u_spr (.clk, .we(s_we), .waddr(ba), .wdata(bus.wdata), .raddr(ra1), .rdata(sr));

  logic [5:0]  hue [0:7];
  logic        night, eco;
  logic        rain;                         // for the scripts only
  logic [15:0] ls_x, ls_y, ls_g, lq_x, lq_y, lq_sel;
  logic [15:0] ln_idx, ln_dist, ln_gene, births, deaths;
  logic [9:0]  pop [0:7];
  logic [9:0]  total;

  logic        r1, rv1, rv2, r2;
  logic [15:0] rq, vq;
  always_ff @(posedge clk) begin
    ra1 <= ba;
    r1  <= bus.re && b_hit && !rst;
    rv1 <= bus.re && v_hit && !rst;
    rv2 <= rv1;
    r2  <= r1;
    rq  <= '0;
    if (!ra1[6] || ra1[5:4] == 2'd0) rq <= sr;
    else if (ra1[6:3] == 4'hC) rq <= {6'b0, pop[ra1[2:0]]};
    else if (ra1[6:3] == 4'hD) rq <= {10'b0, hue[ra1[2:0]]};
    else if (ra1[6:4] == 3'd5)
      case (ra1[3:0])
        4'h0: rq <= {13'b0, eco, rain, night};
        4'h1: rq <= ls_x;
        4'h2: rq <= ls_y;
        4'h3: rq <= ls_g;
        4'h5: rq <= lq_x;
        4'h6: rq <= lq_y;
        4'h7: rq <= lq_sel;
        4'h8: rq <= ln_idx;
        4'h9: rq <= ln_dist;
        4'hA: rq <= ln_gene;
        4'hD: rq <= births;
        4'hE: rq <= deaths;
        4'hF: rq <= {6'b0, total};
        default: ;
      endcase
    rdata <= (r2 ? rq : 16'h0) | (rv2 ? vq : 16'h0);
    if (bus.we && h_hit) hue[ba[2:0]] <= bus.wdata[5:0];
    if (bus.we && b_hit && ba[6:4] == 3'd5)
      case (ba[3:0])
        4'h0: {eco, rain, night} <= bus.wdata[2:0];
        4'h1: ls_x   <= bus.wdata;
        4'h2: ls_y   <= bus.wdata;
        4'h3: ls_g   <= bus.wdata;
        4'h5: lq_x   <= bus.wdata;
        4'h6: lq_y   <= bus.wdata;
        4'h7: lq_sel <= bus.wdata;
        default: ;
      endcase
    if (rst) begin
      {eco, rain, night} <= '0;
      ls_x   <= '0;
      ls_y   <= '0;
      ls_g   <= '0;
      lq_x   <= '0;
      lq_y   <= '0;
      lq_sel <= '0;
      for (int i = 0; i < 8; i++) hue[i] <= '0;
    end
  end

  // commands wait for the next update
  logic        w_spawn, w_kill, w_clear, q_empty, q_full, q_rd;
  spawn_t      q_in, sq_head;
  logic [15:0] kill_i, kill_now;
  logic        kill_v, kill_on;
  logic [7:0]  clear, clear_now, clear_new;
  logic [2:0]  q_wp, q_rp, q_end;            // an update serves what was there when it began, clears before spawns
  assign w_spawn = bus.we && bus.addr == A_LSPAWN;
  assign w_kill  = bus.we && bus.addr == A_LKILL;
  assign w_clear = bus.we && bus.addr == A_LCLEAR;
  assign q_in    = {bus.wdata[15:8], bus.wdata[7:4], bus.wdata[2:0], ls_x[10:0], ls_y[9:0], &ls_g, ls_g[11:0]};
  assign q_empty = q_end == q_rp;
  assign clear_new = !w_clear ? 8'd0 : bus.wdata[3] ? 8'hFF : 8'd1 << bus.wdata[2:0];
  assign q_full  = q_wp == {!q_rp[2], q_rp[1:0]};
  lutram #(.W($bits(spawn_t)), .D(4)) u_q (.clk, .we(w_spawn && !q_full), .waddr(q_wp[1:0]), .wdata(q_in), .raddr(q_rp[1:0]), .rdata(sq_head));

  // ------------------------------------------------------------------- memories
  logic          c_we;
  logic [SW-1:0] c_wa, slot;
  crea_t         c_wd, c_rd, c;
  ram_sdp #(.W($bits(crea_t)), .D(N_LIFE), .LAT(2)) u_pool (.clk, .we(c_we), .waddr(c_wa), .wdata(c_wd), .raddr(slot), .rdata(c_rd));

  logic        vg_we;
  logic [9:0]  vg_a;
  logic [15:0] vg_wd, vg_q;
  assign vg_a = {c.map[2:0], c.x[13:7]};
  ram_tdp #(.W(16), .D(1024)) u_veg (.clk, .a_we(bus.we && v_hit), .a_addr(bus.addr[9:0]), .a_wdata(bus.wdata), .a_rdata(vq),
                                     .b_we(vg_we), .b_addr(vg_a), .b_wdata(vg_wd), .b_rdata(vg_q));

  // running means of each species, times 32
  typedef struct packed {
    logic signed [12:0] vy, vx;
    logic signed [19:0] y;
    logic signed [20:0] x;
  } mean_t;
  logic        m_we;
  mean_t       m_q, m_d, m;
  lutram #(.W($bits(mean_t)), .D(8)) u_mean (.clk, .we(m_we), .waddr(c.sp), .wdata(m_d), .raddr(c.sp), .rdata(m_q));
  assign m_d.x  = m.x + 21'($signed({1'b0, c.x})) - (m.x >>> 5);
  assign m_d.y  = m.y + 20'($signed({1'b0, c.y})) - (m.y >>> 5);
  assign m_d.vx = m.vx + 13'(c.vx) - (m.vx >>> 5);
  assign m_d.vy = m.vy + 13'(c.vy) - (m.vy >>> 5);

  logic [63:0] form_q;
  logic [4:0]  form_a;
  lutram #(.W(64), .D(32), .INIT("life_forms.mem")) u_forms (.clk, .we(1'b0), .waddr(5'd0), .wdata(64'd0), .raddr(form_a), .rdata(form_q));

  // --------------------------------------------------------------------- helpers
  function automatic logic signed [10:0] about0(input logic [7:0] r, input logic [3:0] n4);   // -2^(n-1) .. 2^(n-1), mean 0
    logic [2:0] n;
    n = n4[3] ? 3'd7 : n4[2:0];
    about0 = n == 3'd0 ? 11'sd0 : $signed({4'b0, r[6:0] & ~(7'h7F << n)}) - $signed({4'b0, 7'd1 << (n - 3'd1)}) + $signed({10'b0, r[7]});
  endfunction
  function automatic logic signed [16:0] near(input logic signed [16:0] d, input logic [4:0] s);   // d / 2^s, rounded
    logic signed [16:0] q;
    q = d >>> (s - 5'd1);
    near = s == 5'd0 ? d : (q + 17'sd1) >>> 1;
  endfunction
  function automatic logic signed [10:0] sign_of(input logic signed [11:0] d, input logic [3:0] g);
    sign_of = d == 12'sd0 ? 11'sd0 : d[11] ? -$signed({7'b0, g}) : $signed({7'b0, g});
  endfunction

  // ----------------------------------------------------------------- the sequence
  typedef enum logic [5:0] {
    S_IDLE, S_ADDR, S_WAIT1, S_WAIT2, S_GOT, C_SPEC, C_LIFE, C_WANDER, C_DIFF, C_SCHOOL, C_PUSH, A_LOAD, A_DIST, A_ADD, C_MAX, C_CLAMP, C_MOVE, C_EDGE, C_MEAN,
    E_WAIT1, E_WAIT2, E_WAIT3, E_EAT, E_CHECK, E_GENE, E_BIRTH, C_QUERY, C_QUERY2, S_STORE, S_STEP, S_DONE, N_NEW, N_CLAMP, D_LOOK, D_FORM, D_PIX
  } state_t;
  state_t             state;
  logic               drawing, fresh, awake;
  logic [2:0]         k;                     // word counter
  logic [1:0]         ai;                    // attractor
  logic [15:0]        flags, steer;
  logic [7:0]         limit;                 // largest population
  logic [10:0]        x0, x1;
  logic [9:0]         y0, y1;
  logic signed [10:0] wx, wy;
  logic signed [16:0] dmx, dmy, dvx, dvy;
  logic [7:0]         vmax, vmaxy, need;
  logic [9:0]         vsum;
  logic signed [17:0] nx;
  logic signed [16:0] ny;
  logic [10:0]        at_x;
  logic [9:0]         at_y;
  logic [15:0]        at_s;
  logic signed [11:0] adx, ady;
  logic [11:0]        adist;
  logic               free_v;                // a free slot is known; kept from one update to the next
  logic [SW-1:0]      free_s;
  logic [7:0]         left;                  // creatures of the current spawn command still to come
  logic               left_v;
  logic [9:0]         cnt [0:7];
  logic [9:0]         sum;
  logic [2:0]         mi;
  logic [11:0]        flip;
  logic [11:0]        qdist;
  logic signed [11:0] qdx, qdy;
  logic [15:0]        best_i, best_d, best_g;
  logic [4:0]         pix;
  logic [63:0]        form;
  logic [5:0]         col1, col2, col3;
  logic               flip_x;
  logic               q_any;
  logic [1:0]         px;
  logic [15:0]        glow;
  logic               shine;
  logic [7:0]         veg;
  logic               grazing;

  always_comb begin
    sa = {1'b0, c.sp, k};
    if (state == A_LOAD || state == A_DIST || state == A_ADD) sa = {3'b100, ai, k[1:0]};
    form_a = {sq[15:12], tick_cnt[2] && (c.vx != 8'sd0 || c.vy != 8'sd0)};
  end
  assign q_rd = state == S_DONE ? (left_v && !q_empty) : (state == N_NEW && left == 8'd1);
  assign adist = (adx[11] ? 12'(-adx) : 12'(adx)) + (ady[11] ? 12'(-ady) : 12'(ady));
  assign qdist = (qdx[11] ? 12'(-qdx) : 12'(qdx)) + (qdy[11] ? 12'(-qdy) : 12'(qdy));
  assign px    = form[63:62];
  assign glow  = hash8x(16'(slot), {4'b0, tick_cnt[15:4]});
  assign veg   = c.map[3] ? 8'd0 : vg_q[7:0];
  assign grazing = veg >= 8'd8 && c.energy < 8'd200;

  always_ff @(posedge clk) begin
    c_we       <= 1'b0;
    vg_we      <= 1'b0;
    m_we       <= 1'b0;
    plot.valid <= 1'b0;
    if (w_spawn && !q_full) q_wp <= q_wp + 1'b1;
    if (q_rd) q_rp <= q_rp + 1'b1;
    if (w_kill) begin
      kill_i <= bus.wdata;
      kill_v <= 1'b1;
    end
    clear <= clear | clear_new;
    shine <= glow[1:0] == 2'd0;
    case (state)
      S_IDLE: begin
        slot    <= '0;
        drawing <= draw;
        left_v  <= 1'b0;
        best_i  <= 16'hFFFF;
        best_d  <= 16'hFFFF;
        best_g  <= '0;
        sum     <= '0;
        mi      <= '0;
        for (int i = 0; i < 8; i++) cnt[i] <= '0;
        if (draw) begin
          draw_busy <= 1'b1;
          state     <= S_ADDR;
        end else if (start && !freeze) begin
          busy      <= 1'b1;
          state     <= S_ADDR;
          q_end     <= q_wp;
          clear_now <= clear;
          clear     <= clear_new;
          kill_now  <= kill_i;
          kill_on   <= kill_v;
          kill_v    <= w_kill;
        end
      end
      S_ADDR:  state <= S_WAIT1;
      S_WAIT1: state <= S_WAIT2;
      S_WAIT2: begin
        c     <= c_rd;
        state <= S_GOT;
      end
      S_GOT: begin
        k     <= '0;
        fresh <= 1'b0;
        if (!left_v && !q_empty) begin                       // next spawn command
          left   <= sq_head.count;
          left_v <= 1'b1;
        end
        if (drawing) begin
          if (c.energy == 8'd0 || c.map != view.map) state <= S_STEP;
          else state <= C_SPEC;
        end else if (c.energy == 8'd0) begin
          free_v <= 1'b1;
          free_s <= slot;
          state  <= S_STEP;
          if (left_v && left != 8'd0) state <= N_NEW;
        end else if (clear_now[c.sp] || (kill_on && kill_now == 16'(slot))) begin
          c.energy <= '0;
          c_we     <= 1'b1;
          c_wa     <= slot;
          c_wd     <= {8'd0, c[63:0]};
          state    <= S_GOT;                                 // the slot is free now
        end else state <= C_SPEC;
      end

      // ---- a creature arrives from outside
      N_NEW: begin
        fresh    <= 1'b1;
        free_v   <= 1'b0;
        left     <= left - 1'b1;
        if (left == 8'd1) left_v <= 1'b0;
        c.energy <= 8'd100;
        c.gene   <= sq_head.any ? rng[11:0] : sq_head.gene;
        c.map    <= sq_head.map;
        c.sp     <= sq_head.sp;
        c.vx     <= '0;
        c.vy     <= '0;
        nx       <= $signed({3'b0, sq_head.x, 4'b0}) + $signed({9'b0, rng[16:12], 4'b0}) - 18'sd256;
        ny       <= $signed({3'b0, sq_head.y, 4'b0}) + $signed({8'b0, rng[21:17], 4'b0}) - 17'sd256;
        state    <= C_SPEC;
      end

      // ---- its species
      C_SPEC: begin
        k <= k + 1'b1;
        case (k)
          3'd0: flags <= sq;
          3'd1: steer <= sq;
          3'd2: x0    <= sq[10:0];
          3'd3: x1    <= sq[10:0];
          3'd4: y0    <= sq[9:0];
          3'd5: y1    <= sq[9:0];
          default: begin
            limit <= sq[15:8];
            state <= C_LIFE;
          end
        endcase
      end
      C_LIFE: begin
        k     <= 3'd7;
        ai    <= '0;
        m     <= m_q;
        awake <= flags[0] && (((night ^ c.gene[9]) ? flags[6] : flags[5]) || flags[6:5] == 2'd0);
        wx    <= 11'(c.vx);
        wy    <= 11'(c.vy);
        vsum  <= {2'b0, flags[15:8]} + (c.gene[3] ? {5'b0, flags[15:11]} : 10'd0) + (c.gene[4] ? {4'b0, flags[15:10]} : 10'd0);
        if (fresh) state <= C_EDGE;
        else state <= C_WANDER;
      end

      // ---- steering
      C_WANDER: begin
        vmax <= vsum > 10'd127 ? 8'd127 : vsum[7:0];
        if (rng[31:30] == 2'd0) begin
          wx <= wx + about0(rng[7:0], steer[3:0]);
          wy <= wy + about0(rng[15:8], steer[3:0]);
        end
        if (!awake) begin
          if (drawing) state <= S_STEP;
          else state <= S_STORE;
        end else if (drawing) state <= D_LOOK;
        else if (flags[1]) state <= C_DIFF;                  // LS_SCHOOL
        else state <= C_MAX;
      end
      C_DIFF: begin
        dmx   <= 17'(m.x >>> 5) - $signed({2'b0, c.x});
        dmy   <= 17'(m.y >>> 5) - $signed({3'b0, c.y});
        dvx   <= 17'(m.vx >>> 5) - 17'(wx);
        dvy   <= 17'(m.vy >>> 5) - 17'(wy);
        state <= C_SCHOOL;
      end
      C_SCHOOL: begin
        dmx   <= near(dmx, {1'b0, steer[7:4]} + 5'd4);
        dmy   <= near(dmy, {1'b0, steer[7:4]} + 5'd4);
        wx    <= wx + 11'(near(dvx, {1'b0, steer[11:8]}));
        wy    <= wy + 11'(near(dvy, {1'b0, steer[11:8]}));
        state <= C_PUSH;
      end
      C_PUSH: begin                                          // cohesion, at most 3 a tick
        wx    <= wx + (dmx > 17'sd3 ? 11'sd3 : dmx < -17'sd3 ? -11'sd3 : dmx[10:0]);
        wy    <= wy + (dmy > 17'sd3 ? 11'sd3 : dmy < -17'sd3 ? -11'sd3 : dmy[10:0]);
        state <= C_MAX;
      end
      C_MAX: begin
        if (flags[1] && wx < $signed({4'b0, vmax[7:1]}) && wx > -$signed({4'b0, vmax[7:1]})) wx <= wx[10] ? wx - 11'sd1 : wx + 11'sd1;   // schools keep moving
        vmaxy <= flags[1] ? {1'b0, vmax[7:1]} : vmax;
        k     <= '0;
        if (flags[3]) state <= A_LOAD;                       // LS_LIGHT
        else state <= C_CLAMP;
      end
      A_LOAD: begin
        k <= k + 1'b1;
        case (k[1:0])
          2'd0: at_x <= sq[10:0];
          2'd1: at_y <= sq[9:0];
          2'd2: at_s <= sq;
          default: begin
            adx   <= $signed({1'b0, at_x}) - $signed({1'b0, c.x[14:4]});
            ady   <= $signed({2'b0, at_y}) - $signed({2'b0, c.y[13:4]});
            state <= A_DIST;
            if (!(sq[15] && sq[3:0] == c.map && at_s[{1'b1, c.sp}])) begin
              adx   <= '0;
              ady   <= '0;
              state <= A_ADD;
            end else if (sq[14]) begin                       // repels
              adx <= $signed({1'b0, c.x[14:4]}) - $signed({1'b0, at_x});
              ady <= $signed({2'b0, c.y[13:4]}) - $signed({2'b0, at_y});
            end
          end
        endcase
      end
      A_DIST: begin
        if (adist >= {4'b0, at_s[7:0]} + {7'b0, c.gene[6:5], 3'b0}) begin
          adx <= '0;
          ady <= '0;
        end
        state <= A_ADD;
      end
      A_ADD: begin
        wx <= wx + sign_of(adx, steer[15:12]);
        wy <= wy + sign_of(ady, steer[15:12]);
        k  <= '0;
        ai <= ai + 1'b1;
        if (ai == 2'd3) state <= C_CLAMP;
        else state <= A_LOAD;
      end
      C_CLAMP: begin
        c.vx  <= wx > $signed({3'b0, vmax}) ? vmax : wx < -$signed({3'b0, vmax}) ? -$signed(vmax) : wx[7:0];
        c.vy  <= flags[2] ? 8'sd0 : wy > $signed({3'b0, vmaxy}) ? vmaxy : wy < -$signed({3'b0, vmaxy}) ? -$signed(vmaxy) : wy[7:0];
        state <= C_MOVE;
      end

      // ---- motion inside the habitat
      C_MOVE: begin
        nx    <= $signed({3'b0, c.x}) + 18'(c.vx);
        ny    <= $signed({3'b0, c.y}) + 17'(c.vy);
        state <= C_EDGE;
      end
      C_EDGE: begin
        c.x <= nx[14:0];
        c.y <= flags[2] ? {y1, 4'b0} : ny[13:0];             // LS_GROUND: along the floor
        if (nx < $signed({3'b0, x0, 4'b0})) begin
          c.x  <= {x0, 4'b0};
          c.vx <= -c.vx;
        end else if (nx > $signed({3'b0, x1, 4'b0})) begin
          c.x  <= {x1, 4'b0};
          c.vx <= -c.vx;
        end
        if (!flags[2]) begin
          if (ny < $signed({3'b0, y0, 4'b0})) begin
            c.y  <= {y0, 4'b0};
            c.vy <= -c.vy;
          end else if (ny > $signed({3'b0, y1, 4'b0})) begin
            c.y  <= {y1, 4'b0};
            c.vy <= -c.vy;
          end
        end
        state <= C_MEAN;
      end
      C_MEAN: begin
        m_we <= 1'b1;                                        // m_d is formed from m and c in the next clock
        if (!fresh && flags[4] && eco && (tick_cnt[4:0] + 5'(slot)) == 5'd0) state <= E_WAIT1;
        else state <= C_QUERY;
      end

      // ---- ecology, once a second for each creature
      E_WAIT1: begin
        need  <= c.gene[8:7] == 2'd0 ? 8'd255 : c.gene[8:7] == 2'd1 ? 8'd204 : c.gene[8:7] == 2'd2 ? 8'd170 : 8'd145;
        state <= E_WAIT2;
      end
      E_WAIT2: state <= E_WAIT3;
      E_WAIT3: state <= E_EAT;
      E_EAT: begin
        if (grazing) begin
          vg_we <= 1'b1;
          vg_wd <= {vg_q[15:8], veg - 8'd4};
        end
        c.energy <= c.energy + (grazing ? 8'd6 : 8'd0) - (rng[7:0] <= need ? 8'd1 : 8'd0);
        state    <= E_CHECK;
      end
      E_CHECK: begin
        for (int i = 0; i < 6; i++) flip[i] <= &rng[4*i +: 4];
        if (c.energy == 8'd0) begin
          deaths <= deaths + 1'b1;
          state  <= S_STORE;
        end else if (c.energy > 8'd160 && free_v && pop[c.sp] < {2'b0, limit}) state <= E_GENE;
        else state <= C_QUERY;
      end
      E_GENE: begin
        for (int i = 0; i < 6; i++) flip[i + 6] <= &rng[4*i +: 4];
        state <= E_BIRTH;
      end
      E_BIRTH: begin
        c.energy  <= {1'b0, c.energy[7:1]};
        c_we      <= 1'b1;
        c_wa      <= free_s;
        c_wd      <= {1'b0, c.energy[7:1], c.gene ^ flip, c[51:0]};
        free_v    <= 1'b0;
        births    <= births + 1'b1;
        if (free_s < slot) cnt[c.sp] <= cnt[c.sp] + 1'b1;    // later slots are counted when their turn comes
        pop[c.sp] <= pop[c.sp] + 1'b1;
        state     <= C_QUERY;
      end

      // ---- who is nearest to the point a script asked for
      C_QUERY: begin
        q_any <= lq_sel[{1'b1, c.sp}] && lq_sel[7:4] == c.map;
        qdx   <= $signed({1'b0, c.x[14:4]}) - $signed({1'b0, lq_x[10:0]});
        qdy   <= $signed({2'b0, c.y[13:4]}) - $signed({2'b0, lq_y[9:0]});
        state <= C_QUERY2;
      end
      C_QUERY2: begin
        if (q_any && {4'b0, qdist} < best_d) begin
          best_d <= {4'b0, qdist};
          best_i <= 16'(slot);
          best_g <= {4'b0, c.gene};
        end
        state <= S_STORE;
      end
      S_STORE: begin
        c_we <= 1'b1;
        c_wa <= slot;
        c_wd <= c;
        if (c.energy != 8'd0) cnt[c.sp] <= cnt[c.sp] + 1'b1;
        state <= S_STEP;
      end
      S_STEP: begin
        slot <= slot + 1'b1;
        if (slot != LAST) state <= S_ADDR;
        else if (!drawing) state <= S_DONE;
        else begin
          draw_busy <= 1'b0;
          state     <= S_IDLE;
        end
      end
      S_DONE: begin                                          // publish the counts, one species per clock
        mi      <= mi + 1'b1;
        pop[mi] <= cnt[mi];
        sum     <= sum + cnt[mi];
        left_v  <= 1'b0;                                     // what found no free slot is dropped
        if (mi == 3'd0) begin
          ln_idx  <= best_i;
          ln_dist <= best_d;
          ln_gene <= best_g;
        end
        if (mi == 3'd7) begin
          total <= sum + cnt[7];
          busy  <= 1'b0;
          state <= S_IDLE;
        end
      end

      // ---- drawing: 8 x 4 pixels, feet at y, two bits per pixel
      D_LOOK: begin                                          // k = 7: the look word of the species
        col1   <= hue[c.gene[2:0]];
        col2   <= c.gene[11] ? hue[c.gene[2:0]] : c.gene[10] ? sq[11:6] : sq[5:0];
        col3   <= c.gene[10] ? sq[5:0] : sq[11:6];
        form   <= form_q;
        flip_x <= c.vx[7];
        pix    <= '0;
        if (flags[7] && !shine) state <= S_STEP;  // LS_GLOW
        else state <= D_PIX;
      end
      D_PIX: begin
        pix  <= pix + 1'b1;
        form <= {form[61:0], 2'b00};
        plot <= {px != 2'd0, 12'({1'b0, c.x[14:4]}) + {9'd0, flip_x ? ~pix[2:0] : pix[2:0]} - 12'd4, 12'({2'b0, c.y[13:4]}) + {10'd0, pix[4:3]} - 12'd4,
                 px == 2'd1 ? col1 : px == 2'd2 ? col2 : col3};
        if (pix == 5'd31) state <= S_STEP;
      end
      default: state <= S_IDLE;
    endcase
    if (rst) begin
      state      <= S_IDLE;
      busy       <= 1'b0;
      draw_busy  <= 1'b0;
      c_we       <= 1'b0;
      vg_we      <= 1'b0;
      m_we       <= 1'b0;
      plot.valid <= 1'b0;
      q_wp       <= '0;
      q_rp       <= '0;
      kill_v     <= 1'b0;
      free_v     <= 1'b0;
      clear      <= 8'hFF;                                   // whatever the RAM still holds goes with the first update
      births     <= '0;
      deaths     <= '0;
      total      <= '0;
      ln_idx     <= 16'hFFFF;
      ln_dist    <= 16'hFFFF;
      ln_gene    <= '0;
      for (int i = 0; i < 8; i++) pop[i] <= '0;
    end
  end
  wire unused_l = &{1'b0, view.cam_x, view.cam_y, glow[15:2], ls_x[15:11], ls_y[15:10], lq_x[15:11], lq_y[15:10], lq_sel[3:0]};
endmodule
`default_nettype wire
