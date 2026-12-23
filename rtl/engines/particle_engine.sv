// A pool of particles with gravity, wind, turbulence, drag and tile contact, fed by 16 emitters.
// HARDWARE.md section 8. One particle after the other, about 20 clocks each.
//
// All small fractions are rounded at random, (v + random) >>> n: on average nothing drifts, and
// slow movements stay possible although velocities have only four fraction bits.
`default_nettype none
module particle_engine
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int N_PART = 512
) (
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        start,
  input  logic        freeze,
  output logic        busy,
  input  view_t       view,
  input  logic [31:0] rng,
  output logic        wm_req,    // tile RAM client, see section 6
  output logic [13:0] wm_addr,
  input  logic        wm_gnt,
  input  logic        wm_rvalid,
  input  logic [15:0] wm_rd,
  output logic [3:0]  mt_id,     // map table, combinational
  input  mapdesc_t    mt,
  input  logic        draw,      // start of a draw pass
  output logic        draw_busy,
  output plot_t       plot
);
  localparam int SW = $clog2(N_PART);
  localparam logic [SW-1:0] LAST = SW'(N_PART - 1);

  typedef struct packed {
    logic signed [15:0] x, y;                // 12.4 pixels
    logic signed [7:0]  vx, vy;              // 1/16 pixel per tick
    logic [7:0]         life;                // 0 = free slot
    logic [3:0]         kind;
  } part_t;

  // ------------------------------------------------------------ registers, tables
  logic               e_hit, t_hit, c_hit;
  logic signed [7:0]  wind;
  logic [SW:0]        live, live_n;
  logic [13:0]        drop, drop_n;
  assign e_hit = bus.addr[15:7] == B_EMIT[15:7];
  assign t_hit = bus.addr[15:6] == B_PTYPE[15:6];
  assign c_hit = bus.addr[15:5] == B_PART[15:5];

  logic        em_we, clr;                   // clr: the burst count of an emitter has been taken
  logic [6:0]  em_wa, em_a, ra1;
  logic [15:0] em_wd, em_q, em_r;
  logic [5:0]  pt_a;
  logic [15:0] pt_q, pt_r;
  assign em_we = (bus.we && e_hit) || clr;
  assign em_wa = (bus.we && e_hit) ? bus.addr[6:0] : em_a;
  assign em_wd = (bus.we && e_hit) ? bus.wdata : {8'h00, em_q[7:0]};
  lutram #(.W(16), .D(128)) u_em  (.clk, .we(em_we), .waddr(em_wa), .wdata(em_wd), .raddr(em_a), .rdata(em_q));
  lutram #(.W(16), .D(128)) u_emr (.clk, .we(em_we), .waddr(em_wa), .wdata(em_wd), .raddr(ra1), .rdata(em_r));
  lutram #(.W(16), .D(64))  u_pt  (.clk, .we(bus.we && t_hit), .waddr(bus.addr[5:0]), .wdata(bus.wdata), .raddr(pt_a), .rdata(pt_q));
  lutram #(.W(16), .D(64))  u_ptr (.clk, .we(bus.we && t_hit), .waddr(bus.addr[5:0]), .wdata(bus.wdata), .raddr(ra1[5:0]), .rdata(pt_r));

  logic        re1, rt1, rc1;
  logic [15:0] rq;
  always_ff @(posedge clk) begin
    ra1 <= bus.addr[6:0];
    re1 <= bus.re && e_hit && !rst;
    rt1 <= bus.re && t_hit && !rst;
    rc1 <= bus.re && c_hit && !rst;
    rq  <= '0;
    if (re1) rq <= em_r;
    if (rt1) rq <= pt_r;
    if (rc1)
      case (ra1[4:0])
        5'd0: rq <= 16'(wind);
        5'd1: rq <= 16'(live);
        5'd3: rq <= {2'b0, drop};
        default: ;
      endcase
    rdata <= rq;
    if (bus.we && c_hit && bus.addr[4:0] == 5'd0)
      wind <= $signed(bus.wdata) > 16'sd127 ? 8'sd127 : $signed(bus.wdata) < -16'sd127 ? -8'sd127 : bus.wdata[7:0];
    if (rst) wind <= '0;
  end

  // ------------------------------------------------------------------------ pool
  logic          p_we;
  logic [SW-1:0] slot, slot_w;
  part_t         p_wd, p_rd, p;
  ram_sdp #(.W($bits(part_t)), .D(N_PART), .LAT(2)) u_pool (.clk, .we(p_we), .waddr(slot_w), .wdata(p_wd), .raddr(slot), .rdata(p_rd));

  // ----------------------------------------------------------------- random helpers
  function automatic logic [6:0] below(input logic [6:0] r, input logic [2:0] n);   // 0 .. 2^n - 1
    below = r & ~(7'h7F << n);
  endfunction
  function automatic logic signed [8:0] about0(input logic [7:0] r, input logic [2:0] n);   // -2^(n-1) .. 2^(n-1), mean 0
    about0 = n == 3'd0 ? 9'sd0 : $signed({2'b0, below(r[6:0], n)}) - $signed({2'b0, 7'd1 << (n - 3'd1)}) + $signed({8'b0, r[7]});
  endfunction
  function automatic logic signed [9:0] frac(input logic signed [9:0] v, input logic [6:0] r, input logic [2:0] n);   // v / 2^n on average
    frac = 10'((11'(v) + $signed({4'b0, below(r, n)})) >>> n);
  endfunction
  function automatic logic signed [7:0] lim(input logic signed [9:0] v);
    lim = v > 10'sd127 ? 8'sd127 : v < -10'sd127 ? -8'sd127 : v[7:0];
  endfunction
  function automatic logic [2:0] cap7(input logic [3:0] n);
    cap7 = n[3] ? 3'd7 : n[2:0];
  endfunction

  // ------------------------------------------------------------------- state machine
  typedef enum logic [4:0] {
    S_IDLE, E_RATE, E_CTL, S_ADDR, S_WAIT1, S_WAIT2, S_GOT, U_DYN, U_HIT, U_TURB, U_DRAG, U_LIM, U_MOVE, U_VIEW, U_TILE1, U_TILE2, U_TILE3, U_REQ, U_TILE,
    U_CONT, N_WORDS, N_SUM, N_POS, S_STORE, S_STEP, E_DROP, D_SHAPE, D_COL0, D_COL1, D_PLOT
  } state_t;
  state_t             state;
  logic               drawing, wiping, wipe;     // what this pass over the pool does; wipe = requested
  logic [3:0]         em;                        // emitter of the emitter pass, or next one to serve
  logic [2:0]         nk;                        // word of the emitter while spawning
  logic [15:0]        owe;                       // emitters with a debt
  logic [15:0]        rate;
  logic [7:0]         acc_q;
  logic [9:0]         debt_q, debt_d;
  logic               debt_we, acc_we;
  logic [16:0]        esum;
  logic [15:0]        dyn, hit;
  logic signed [9:0]  wx, wy;                    // velocities while they are worked on
  logic signed [15:0] ox, oy;                    // old position
  logic signed [12:0] sx, sy;                    // distance from the view
  logic signed [12:0] sxr;
  logic [10:0]        wmask;
  logic [7:0]         m_a, m_b;
  logic [15:0]        m_p;
  logic [7:0]         sz_h, l0;
  logic [11:0]        spread;
  logic [11:0]        off_x;
  logic               solid, oob;
  logic signed [8:0]  tx, ty;
  logic [2:0]         pix, pixn;
  logic [5:0]         colour;
  logic signed [2:0]  dx, dy;
  assign mt_id = view.map;
  lutram #(.W(8), .D(16))  u_acc  (.clk, .we(acc_we), .waddr(em), .wdata(esum[7:0]), .raddr(em), .rdata(acc_q));
  lutram #(.W(10), .D(16)) u_debt (.clk, .we(debt_we), .waddr(em), .wdata(debt_d), .raddr(em), .rdata(debt_q));
  assign esum = {9'b0, acc_q} + {1'b0, rate};
  logic [9:0] due;
  assign due = (em_q[0] ? {1'b0, esum[16:8]} : 10'd0) + {2'b0, em_q[15:8]};
  assign tx  = p.x[15:7];
  assign ty  = p.y[15:7];
  assign wmask = {mt.w, 3'b000} - 11'd1;
  assign sxr = mt.wrap ? $signed({2'b0, 11'(sx + 13'sd176) & wmask}) - 13'sd176 : sx;       // the shorter way round

  // everything addressed by the state
  always_comb begin
    em_a = {em, 3'd7};
    if (state == E_RATE) em_a = {em, 3'd5};
    if (state == N_WORDS) em_a = {em, nk};
    pt_a = {p.kind, 2'd0};
    if (state == U_HIT || state == D_SHAPE) pt_a[1:0] = 2'd1;
    if (state == D_COL0) pt_a[1:0] = 2'd2;
    if (state == D_COL1) pt_a[1:0] = 2'd3;
    clr     = state == E_CTL && !(bus.we && e_hit);
    acc_we  = clr && em_q[0];
    debt_we = clr || (state == N_SUM);
    debt_d  = state == N_SUM ? debt_q - 10'd1 : due;
  end

  // pixels of the shapes
  always_comb begin
    pixn = 3'd1;
    dx   = 3'sd0;
    dy   = 3'sd0;
    case (hit[8:6])
      3'd1: begin pixn = 3'd2; dy = {2'b0, pix[0]}; end
      3'd2: begin pixn = 3'd2; dx = {2'b0, pix[0]}; end
      3'd3: begin pixn = 3'd4; dx = {2'b0, pix[0]}; dy = {2'b0, pix[1]}; end
      3'd4: begin
        pixn = 3'd5;
        dx   = pix == 3'd1 ? 3'sd1 : pix == 3'd2 ? -3'sd1 : 3'sd0;
        dy   = pix == 3'd3 ? 3'sd1 : pix == 3'd4 ? -3'sd1 : 3'sd0;
      end
      3'd5: begin pixn = 3'd4; dy = -$signed(pix); end
      3'd6: begin pixn = 3'd3; dy = -$signed(pix); dx = p.vx == 8'sd0 ? 3'sd0 : p.vx[7] ? $signed(pix) : -$signed(pix); end
      default: ;
    endcase
  end

  always_ff @(posedge clk) begin
    p_we       <= 1'b0;
    plot.valid <= 1'b0;
    m_p        <= m_a * m_b;
    if (bus.we && c_hit && bus.addr[4:0] == 5'd2 && bus.wdata[0]) begin
      wipe <= 1'b1;
      busy <= 1'b1;
    end
    case (state)
      S_IDLE: begin
        slot    <= '0;
        em      <= '0;
        drawing <= 1'b0;
        wiping  <= 1'b0;
        live_n  <= '0;
        drop_n  <= '0;
        owe     <= '0;
        if (draw) begin
          drawing   <= 1'b1;
          draw_busy <= 1'b1;
          state     <= S_ADDR;
        end else if (wipe) begin
          busy   <= 1'b1;
          wiping <= 1'b1;
          wipe   <= 1'b0;
          state  <= S_ADDR;
        end else if (start && !freeze) begin
          busy  <= 1'b1;
          state <= E_RATE;
        end
      end

      // ---- what every emitter owes this tick
      E_RATE: begin
        rate  <= em_q;
        state <= E_CTL;
      end
      E_CTL:
        if (clr) begin
          owe[em] <= due != 10'd0;
          em      <= em + 1'b1;
          if (em == 4'd15) state <= S_ADDR;
          else             state <= E_RATE;
        end

      // ---- the next slot
      S_ADDR:  state <= S_WAIT1;
      S_WAIT1: state <= S_WAIT2;
      S_WAIT2: begin
        p     <= p_rd;
        state <= S_GOT;
      end
      S_GOT: begin
        ox <= p.x;
        oy <= p.y;
        nk <= '0;
        if (wiping) begin
          p.life <= '0;
          state  <= S_STORE;
        end else if (p.life == 8'd0) begin
          if (drawing || owe == 16'd0) state <= S_STEP;
          else if (owe[em]) state <= N_WORDS;
          else em <= em + 1'b1;                          // look for the next emitter with a debt
        end else if (drawing) state <= D_SHAPE;
        else begin
          p.life <= p.life - 1'b1;
          if (p.life == 8'd1) state <= S_STORE;
          else                state <= U_DYN;
        end
      end

      // ---- forces
      U_DYN: begin
        dyn   <= pt_q;
        state <= U_HIT;
      end
      U_HIT: begin
        hit   <= pt_q;
        wy    <= 10'(p.vy) + frac(10'($signed(dyn[7:0])), rng[6:0], 3'd4);
        wx    <= 10'(p.vx) + (dyn[11] ? frac(10'(wind) - 10'(p.vx), rng[13:7], dyn[10:8]) : 10'sd0);
        state <= U_TURB;
      end
      U_TURB: begin
        wx    <= wx + 10'(about0(rng[21:14], cap7(dyn[15:12])));
        wy    <= wy + 10'(about0(rng[29:22], dyn[15:12] == 4'd0 ? 3'd0 : cap7(dyn[15:12]) - 3'd1));
        state <= U_DRAG;
      end
      U_DRAG: begin
        if (hit[11:9] != 3'd0) begin
          wx <= wx - frac(wx, rng[9:3], hit[11:9]);
          wy <= wy - frac(wy, rng[26:20], hit[11:9]);
        end
        state <= U_LIM;
      end
      U_LIM: begin
        p.vx  <= lim(wx);
        p.vy  <= lim(wy);
        state <= U_MOVE;
      end
      U_MOVE: begin
        p.x   <= p.x + 16'(p.vx);
        p.y   <= p.y + 16'(p.vy);
        state <= U_VIEW;
      end
      U_VIEW: begin
        sx    <= 13'($signed(p.x[15:4])) - 13'(view.cam_x);
        sy    <= 13'($signed(p.y[15:4])) - 13'(view.cam_y);
        state <= U_TILE1;
      end
      U_TILE1: begin                                       // too far away?
        m_a   <= ty[7:0];
        m_b   <= mt.w;
        oob   <= ty < 9'sd0 || ty >= $signed({2'b0, mt.h}) || (!mt.wrap && (tx < 9'sd0 || tx >= $signed({1'b0, mt.w})));
        if (hit[1:0] == 2'd0) state <= S_STORE;
        else state <= U_TILE2;
        if (sxr < -13'sd64 || sxr > 13'sd223 || sy < -13'sd64 || sy > 13'sd127) begin
          p.life <= '0;
          state  <= S_STORE;
        end
      end

      // ---- tile contact
      U_TILE2:
        if (oob) state <= S_STORE;
        else state <= U_TILE3;
      U_TILE3: begin
        wm_addr <= mt.base + m_p[13:0] + {6'b0, mt.wrap ? tx[7:0] & (mt.w - 8'd1) : tx[7:0]};
        wm_req  <= 1'b1;
        state   <= U_REQ;
      end
      U_REQ:
        if (wm_gnt) begin
          wm_req <= 1'b0;
          state  <= U_TILE;
        end
      U_TILE:
        if (wm_rvalid) begin
          solid <= wm_rd[15:14] == TA_SOLID[1:0] || (wm_rd[15:14] == TA_PLATFORM[1:0] && p.vy > 8'sd0);
          state <= U_CONT;
        end
      U_CONT: begin
        if (solid) begin
          case (hit[1:0])
            2'd1: begin                                    // turn into something else, or vanish
              p.kind <= hit[5:2];
              p.life <= hit[5:2] == 4'd0 ? 8'd0 : 8'd6;
              p.vy   <= -8'sd8;
              p.vx   <= $signed({4'b0, rng[3:0]}) - 8'sd8;
              p.y    <= oy;
              p.x    <= ox;
            end
            2'd2: begin                                    // bounce
              p.x  <= ox;
              p.y  <= oy;
              p.vy <= (p.vy < 8'sd4 && p.vy > -8'sd4) ? 8'sd0 : -(p.vy >>> 1);
              p.vx <= (p.vy < 8'sd4 && p.vy > -8'sd4) ? 8'sd0 : p.vx - (p.vx >>> 2);
            end
            default: begin                                 // stick
              p.x  <= ox;
              p.y  <= oy;
              p.vx <= '0;
              p.vy <= '0;
            end
          endcase
        end
        state <= S_STORE;
      end

      // ---- a new particle: collect the words of the emitter
      N_WORDS: begin
        nk <= nk + 1'b1;
        case (nk)
          3'd0: ox <= {em_q[11:0], 4'b0};
          3'd1: oy <= {em_q[11:0], 4'b0};
          3'd2: begin
            m_a  <= rng[7:0];
            m_b  <= em_q[7:0];
            sz_h <= em_q[15:8];
          end
          3'd3: begin
            {wy, wx} <= {{2{em_q[15]}}, em_q[15:8], {2{em_q[7]}}, em_q[7:0]};
            m_a <= rng[15:8];
            m_b <= sz_h;
          end
          3'd4: begin
            spread <= em_q[11:0];
            off_x  <= m_p[15:4];
          end
          3'd5: oy <= oy + $signed({4'b0, m_p[15:4]});
          3'd6: begin
            l0     <= em_q[7:0];
            p.kind <= em_q[11:8];
            wx     <= wx + 10'(about0(rng[7:0], cap7(spread[3:0])));
            wy     <= wy + 10'(about0(rng[15:8], cap7(spread[7:4])));
          end
          default: begin
            ox    <= ox + $signed({4'b0, off_x}) + (em_q[1] ? {view.cam_x, 4'b0} : 16'sd0);
            oy    <= oy + (em_q[1] ? {view.cam_y, 4'b0} : 16'sd0);
            state <= N_SUM;
          end
        endcase
      end
      N_SUM: begin                                         // debt of this emitter - 1
        owe[em] <= debt_q != 10'd1;
        em      <= em + 1'b1;
        p.x     <= ox;
        p.y     <= oy;
        p.vx    <= lim(wx);
        p.vy    <= lim(wy);
        wx      <= $signed({2'b0, l0}) + $signed({3'b0, below(rng[22:16], cap7(spread[11:8]))});
        state   <= N_POS;
      end
      N_POS: begin
        p.life <= wx > 10'sd255 ? 8'd255 : wx == 10'sd0 ? 8'd1 : wx[7:0];
        state  <= S_STORE;
      end

      S_STORE: begin
        p_we   <= 1'b1;
        p_wd   <= p;
        slot_w <= slot;
        if (p.life != 8'd0) live_n <= live_n + 1'b1;
        state  <= S_STEP;
      end
      S_STEP: begin
        slot <= slot + 1'b1;
        state <= S_ADDR;
        if (slot == LAST) begin
          em    <= '0;
          state <= S_IDLE;
          if (drawing) draw_busy <= 1'b0;
          else if (wiping) begin
            live <= '0;
            busy <= wipe;
          end else state <= E_DROP;
        end
      end
      E_DROP: begin                                        // what found no free slot
        em <= em + 1'b1;
        if (owe[em]) drop_n <= drop_n + {4'b0, debt_q};
        if (em == 4'd15) begin
          drop  <= drop_n + (owe[em] ? {4'b0, debt_q} : 14'd0);
          live  <= live_n;
          busy  <= wipe;
          state <= S_IDLE;
        end
      end

      // ---- drawing
      D_SHAPE: begin
        hit   <= pt_q;
        pix   <= '0;
        state <= D_COL0;
        if ((pt_q[12] && (p.life[2:1] ^ slot[2:1]) == 2'd0) || (pt_q[8:6] == 3'd7 && !p.life[1])) state <= S_STEP;
      end
      D_COL0: begin                                        // colour by age: life >> shift = 0, 1, 2, 3 or more
        case (8'(p.life >> pt_q[15:12]))
          8'd0: colour <= pt_q[5:0];
          8'd1: colour <= pt_q[11:6];
          default: ;
        endcase
        dyn[1:0] <= |8'(p.life >> pt_q[15:12]) == 1'b0 ? 2'd0 : 8'(p.life >> pt_q[15:12]) > 8'd3 ? 2'd3 : 2'(p.life >> pt_q[15:12]);
        state    <= D_COL1;
      end
      D_COL1: begin
        if (dyn[1]) colour <= dyn[0] ? pt_q[11:6] : pt_q[5:0];
        state <= D_PLOT;
      end
      D_PLOT: begin
        plot  <= {1'b1, 12'($signed(p.x[15:4]) + 12'(dx)), 12'($signed(p.y[15:4]) + 12'(dy)), colour};
        pix   <= pix + 1'b1;
        if (pix + 1'b1 == pixn) state <= S_STEP;
      end
      default: state <= S_IDLE;
    endcase
    if (rst) begin
      state      <= S_IDLE;
      busy       <= 1'b1;                                  // starts with an empty pool
      wipe       <= 1'b1;
      draw_busy  <= 1'b0;
      wm_req     <= 1'b0;
      p_we       <= 1'b0;
      live       <= '0;
      drop       <= '0;
      plot.valid <= 1'b0;
    end
  end
  wire unused_p = &{1'b0, rng[31:30], wm_rd[13:0], m_p[3:0], tx[8], hit[15:12]};
endmodule
`default_nettype wire
