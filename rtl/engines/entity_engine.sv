// Motion, animation, contacts and overlaps of all 64 entities, once per tick.
// HARDWARE.md section 7; tb/ref/motion.py is the reference model.
//
// One entity after the other: read its words, animate, move with tile probes, write back.
// Then every pair of sensing entities is compared, one pair per clock, into the HIT matrix.
// Threads sleep meanwhile, so nobody sees a half-finished world.
`default_nettype none
module entity_engine
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        start,
  input  logic        freeze,    // animate only
  output logic        busy,
  output logic [9:0]  ent_addr,  // entity RAM port B
  output logic        ent_we,
  output logic [15:0] ent_wdata,
  input  logic [15:0] ent_rdata, // 2 clocks after ent_addr
  output logic        wm_req,    // tile RAM client, see section 6
  output logic [13:0] wm_addr,
  input  logic        wm_gnt,
  input  logic        wm_rvalid,
  input  logic [15:0] wm_rd,
  output logic [3:0]  mt_id,     // map table, combinational
  input  mapdesc_t    mt
);
  localparam logic signed [9:0] VLIM = 10'sd224;       // faster falls could cut a tile corner

  // ------------------------------------------------------------------ registers
  logic [7:0]  grav, vmax, fric;
  logic [9:0]  water_lo, water_hi, ladder_lo, ladder_hi;
  logic        phys_hit, hit_hit;
  assign phys_hit = bus.addr[15:3] == A_SYS_GRAV[15:3];               // 0x1430..0x1437
  assign hit_hit  = bus.addr[15:8] == B_HIT[15:8];
  always_ff @(posedge clk) begin
    if (bus.we && phys_hit)
      case (bus.addr[2:0])
        3'd0: grav      <= bus.wdata[7:0];
        3'd1: vmax      <= bus.wdata > 16'd224 ? 8'd224 : bus.wdata[7:0];
        3'd2: fric      <= bus.wdata[7:0];
        3'd3: water_lo  <= bus.wdata[9:0];
        3'd4: water_hi  <= bus.wdata[9:0];
        3'd5: ladder_lo <= bus.wdata[9:0];
        3'd6: ladder_hi <= bus.wdata[9:0];
        default: ;
      endcase
    if (rst) begin
      grav      <= 8'd9;
      vmax      <= 8'd160;
      fric      <= 8'd3;
      water_lo  <= 10'h3FF;
      water_hi  <= 10'h000;
      ladder_lo <= 10'h3FF;
      ladder_hi <= 10'h000;
    end
  end

  logic        re_p1, re_p2, re_h1, re_h2;
  logic [2:0]  ra1;
  logic [7:0]  ha1;
  logic [15:0] pq2, hq2, hit_rd;
  always_ff @(posedge clk) begin
    re_p1 <= bus.re && phys_hit && !rst;
    re_h1 <= bus.re && hit_hit && !rst;
    ra1   <= bus.addr[2:0];
    ha1   <= bus.addr[7:0];
    re_p2 <= re_p1;
    re_h2 <= re_h1;
    case (ra1)
      3'd0: pq2 <= {8'b0, grav};
      3'd1: pq2 <= {8'b0, vmax};
      3'd2: pq2 <= {8'b0, fric};
      3'd3: pq2 <= {6'b0, water_lo};
      3'd4: pq2 <= {6'b0, water_hi};
      3'd5: pq2 <= {6'b0, ladder_lo};
      3'd6: pq2 <= {6'b0, ladder_hi};
      default: pq2 <= '0;
    endcase
    hq2   <= hit_rd;
    rdata <= (re_p2 ? pq2 : 16'h0) | (re_h2 ? hq2 : 16'h0);
  end

  // --------------------------------------------------------------- entity state
  typedef enum logic [4:0] {
    S_IDLE, S_READ, S_ANIM, S_CLAMP, S_GRAV, S_SIDE, S_SIDE_W, S_STEP, S_STEP_W, S_WALL, S_EDGE, S_EDGE2, S_DOWN, S_DOWN_W,
    S_MID, S_MID_W, S_FEET, S_FEET_W, S_FRIC, S_WRITE, S_NEXT, H_LOAD, H_LOAD2, H_ROW, H_TAIL
  } state_t;
  state_t             state;
  logic [5:0]         e;                       // entity
  logic [3:0]         k, k1, k2;               // word counter and its delays
  logic               kv1, kv2;
  logic signed [15:0] x, y;
  logic signed [9:0]  vx, vy;
  logic [15:0]        fl, actl, ast;
  logic [3:0]         nf;
  logic [3:0]         map;
  logic               fric_on;
  logic [5:0]         hw, hh;
  logic [5:0]         con;
  logic               was_down, was_wet;       // contacts of the tick before
  logic [9:0]         under;
  logic               moved;                   // the motion part ran, write its words back
  assign mt_id = map;

  function automatic logic signed [9:0] clampv(input logic signed [15:0] v, input logic signed [9:0] top);
    if (v > 16'(top))          clampv = top;
    else if (v < -16'sd255)    clampv = -10'sd255;
    else                       clampv = v[9:0];
  endfunction

  // order in which the words are fetched
  function automatic logic [3:0] word_of(input logic [3:0] n);
    case (n)
      4'd0: word_of = 4'd4;    // flags first: an unused slot is left at once
      4'd1: word_of = 4'd8;    4'd2: word_of = 4'd9;    4'd3: word_of = 4'd7;
      4'd4: word_of = 4'd5;    4'd5: word_of = 4'd10;   4'd6: word_of = 4'd11;
      4'd7: word_of = 4'd0;    4'd8: word_of = 4'd1;    4'd9: word_of = 4'd2;
      default: word_of = 4'd3;
    endcase
  endfunction

  // ---------------------------------------------------------------- tile probes
  // Looks at a column of rows (up from p_row to p_end) or a row of columns (p_col to p_end), 8 pixels apart,
  // the last pixel always included.
  typedef enum logic [2:0] {P_IDLE, P_MUL, P_MUL2, P_ADDR, P_REQ, P_WAIT} pstate_t;
  pstate_t            ps;
  logic               p_go, p_up, p_done;
  logic signed [11:0] p_col, p_row, p_end;
  logic signed [11:0] q_col, q_row;
  logic signed [8:0]  low;                     // lowest tile row of the body
  logic               r_solid, r_plat, r_high;
  logic [9:0]         r_tile;
  logic [6:0]         m_a;
  logic [7:0]         m_b;
  logic [13:0]        m_p;
  logic [7:0]         tx;
  logic               oob;
  logic signed [8:0]  q_tx, q_ty;
  logic signed [11:0] q_left;                  // distance to the last probe
  assign q_tx   = q_col[11:3];
  assign q_ty   = q_row[11:3];
  assign q_left = p_up ? q_row - p_end : p_end - q_col;
  always_ff @(posedge clk) begin
    p_done <= 1'b0;
    case (ps)
      P_IDLE:
        if (p_go) begin
          q_col   <= p_col;
          q_row   <= p_row;
          r_solid <= 1'b0;
          r_plat  <= 1'b0;
          r_high  <= 1'b0;
          ps      <= P_MUL;
        end
      P_MUL: begin
        m_a <= q_ty[6:0];
        m_b <= mt.w;
        tx  <= mt.wrap ? q_tx[7:0] & (mt.w - 8'd1) : q_tx[7:0];
        oob <= q_ty < 9'sd0 || q_ty >= $signed({2'b0, mt.h}) || (!mt.wrap && (q_tx < 9'sd0 || q_tx >= $signed({1'b0, mt.w})));
        ps  <= P_MUL2;
      end
      P_MUL2: begin
        m_p <= 14'(m_a * m_b);
        ps  <= P_ADDR;
      end
      P_ADDR: begin
        wm_addr <= mt.base + m_p + {6'b0, tx};
        wm_req  <= 1'b1;
        ps      <= P_REQ;
      end
      P_REQ:
        if (wm_gnt) begin
          wm_req <= 1'b0;
          ps     <= P_WAIT;
        end
      default:                                 // P_WAIT
        if (wm_rvalid) begin
          r_tile <= oob ? 10'd0 : wm_rd[9:0];
          if (!oob && wm_rd[15:14] == TA_SOLID[1:0]) begin
            r_solid <= 1'b1;
            if (q_ty != low) r_high <= 1'b1;
          end
          if (!oob && wm_rd[15:14] == TA_PLATFORM[1:0]) r_plat <= 1'b1;
          if (q_left == 12'sd0) begin
            p_done <= 1'b1;
            ps     <= P_IDLE;
          end else begin
            if (p_up) q_row <= q_left < 12'sd8 ? p_end : q_row - 12'sd8;
            else      q_col <= q_left < 12'sd8 ? p_end : q_col + 12'sd8;
            ps <= P_MUL;
          end
        end
    endcase
    if (rst) begin
      ps     <= P_IDLE;
      wm_req <= 1'b0;
    end
  end

  // ------------------------------------------------------------ boxes and HIT
  typedef struct packed {
    logic               on;
    logic [3:0]         map;
    logic signed [10:0] x, y;
    logic [5:0]         hw, hh;
  } box_t;
  box_t        box_w, box_r, bi, bj;
  logic        box_we;
  logic [5:0]  box_ra, hj, hj1, hj2, hj3;
  logic        hv1, hv2, hv3;
  logic        near_x, near_y, near_m, hwrap;
  logic signed [11:0] dx, dy;
  logic signed [11:0] dxr;
  logic [6:0]  sw;
  logic [5:0]  bjh;
  logic        big;
  logic [14:0] acc;
  logic        hm_we;
  logic [7:0]  hm_wa;
  logic [15:0] hm_wd;
  lutram #(.W($bits(box_t)), .D(64)) u_box (.clk, .we(box_we), .waddr(e), .wdata(box_w), .raddr(box_ra), .rdata(box_r));
  lutram #(.W(16), .D(256))          u_hit (.clk, .we(hm_we), .waddr(hm_wa), .wdata(hm_wd), .raddr(ha1), .rdata(hit_rd));
  assign box_ra = state == H_LOAD ? e : hj;
  // on a wrapping map (512 or 1024 px) the shorter way round counts
  assign dxr = !hwrap ? dx : big ? {{2{dx[9]}}, dx[9:0]} : {{3{dx[8]}}, dx[8:0]};

  // ------------------------------------------------------------- helper values
  logic signed [10:0] px, py;
  logic signed [15:0] nx, ny;
  logic signed [10:0] npx, npy;
  logic               right;
  logic signed [11:0] top_y;                   // top of the lowest tile row, in pixels
  logic signed [16:0] ysum;
  logic signed [9:0]  vx0;
  logic signed [11:0] wall_x;
  logic               fr_wrap;
  logic signed [11:0] map_w;
  logic [7:0]         g_now, v_now;
  logic signed [9:0]  vg;
  logic               f_last;
  logic               tick_f;
  assign px    = x[15:5];
  assign py    = y[15:5];
  assign npx   = nx[15:5];
  assign npy   = ny[15:5];
  assign right = !vx[9];
  assign top_y = {low, 3'b000};
  assign ysum  = 17'(y) + 17'(vy);
  assign g_now = was_wet ? {2'b0, grav[7:2]} : grav;            // slow fall in water
  assign v_now = was_wet ? {2'b0, vmax[7:2]} : vmax;
  assign vg    = vy + $signed({2'b0, g_now});
  assign f_last = ast[3:0] >= nf;
  assign tick_f = ast[8:4] >= actl[4:0];

  // write-back list
  logic [2:0]  wk;
  logic        fl_dirty, actl_dirty;
  always_ff @(posedge clk) begin
    k1  <= k;
    k2  <= k1;
    kv1 <= state == S_READ;
    kv2 <= kv1;
    p_go   <= 1'b0;
    ent_we <= 1'b0;
    box_we <= 1'b0;
    hm_we  <= 1'b0;
    case (state)
      S_IDLE: begin
        e    <= '0;
        k    <= '0;
        kv1  <= 1'b0;
        kv2  <= 1'b0;
        if (start) begin
          busy     <= 1'b1;
          state    <= S_READ;
          ent_addr <= {6'd0, word_of(4'd0)};
        end
      end

      // ---- fetch
      S_READ: begin
        if (k != 4'd10) begin
          k        <= k + 1'b1;
          ent_addr <= {e, word_of(k + 1'b1)};
        end
        if (kv2)
          case (word_of(k2))
            4'd4: begin
              fl <= ent_rdata;
              if (!ent_rdata[0]) begin                     // EF_ACTIVE
                box_w  <= '0;
                box_we <= 1'b1;
                state  <= S_NEXT;
              end
            end
            4'd8:  actl <= ent_rdata;
            4'd9:  ast  <= ent_rdata;
            4'd7:  nf   <= ent_rdata[14:11];
            4'd5: begin
              map     <= ent_rdata[3:0];
              fric_on <= ent_rdata[15];
            end
            4'd10: begin
              hw <= ent_rdata[5:0]  == 6'd0 ? 6'd1 : ent_rdata[5:0];
              hh <= ent_rdata[13:8] == 6'd0 ? 6'd1 : ent_rdata[13:8];
            end
            4'd11: begin
              was_down <= ent_rdata[0];
              was_wet  <= ent_rdata[4];
            end
            4'd0:  x  <= ent_rdata;
            4'd1:  y  <= ent_rdata;
            4'd2:  vx <= clampv(ent_rdata, 10'sd255);
            default: begin
              vy    <= clampv(ent_rdata, VLIM);
              state <= S_ANIM;
            end
          endcase
        fl_dirty   <= 1'b0;
        actl_dirty <= 1'b0;
        moved      <= 1'b0;
      end

      // ---- animation
      S_ANIM: begin
        if (actl[7]) begin
          ast        <= '0;
          actl[7]    <= 1'b0;
          actl_dirty <= 1'b1;
        end else if (actl[6:5] == AM_HOLD[1:0]) begin
          ast <= {12'b0, actl[11:8]};
        end else if (!tick_f) begin
          ast[8:4] <= ast[8:4] + 1'b1;
        end else begin
          ast[8:4] <= '0;
          case (actl[6:5])
            AM_LOOP[1:0]: ast[3:0] <= f_last ? 4'd0 : ast[3:0] + 1'b1;
            AM_ONCE[1:0]: if (f_last) begin
                            ast[3:0] <= nf;
                            ast[15]  <= 1'b1;
                          end else ast[3:0] <= ast[3:0] + 1'b1;
            default:                                        // ping-pong
              if (nf == 4'd0) ast[3:0] <= 4'd0;
              else if (!ast[9]) begin
                ast[3:0] <= f_last ? nf - 1'b1 : ast[3:0] + 1'b1;
                ast[9]   <= f_last;
              end else begin
                ast[3:0] <= ast[3:0] == 4'd0 ? 4'd1 : ast[3:0] - 1'b1;
                ast[9]   <= ast[3:0] != 4'd0;
              end
          endcase
        end
        k <= '0;
        if (fl[1] && !freeze) state <= S_CLAMP;             // EF_PHYS
        else                  state <= S_WRITE;
      end

      // ---- motion
      S_CLAMP: begin                                        // velocities were limited while reading
        moved <= 1'b1;
        con   <= '0;
        under <= '0;
        if (fl[2]) vy <= vg > $signed({2'b0, v_now}) ? $signed({2'b0, v_now}) : vg;
        nx    <= x + 16'(vx);
        vx0   <= vx;
        low   <= 9'((py - 11'sd1) >>> 3);
        state <= S_GRAV;
      end
      S_GRAV:
        if (!fl[3]) state <= S_EDGE2;
        else if (vx != 10'sd0) state <= S_SIDE;
        else state <= S_EDGE;
      S_SIDE: begin
        p_up  <= 1'b1;
        p_col <= right ? 12'(npx) + $signed({6'b0, hw}) - 12'sd1 : 12'(npx) - $signed({6'b0, hw});
        p_row <= 12'(py) - 12'sd1;
        p_end <= 12'(py) - $signed({6'b0, hh});
        p_go  <= 1'b1;
        state <= S_SIDE_W;
      end
      S_SIDE_W:
        if (p_done) begin
          wall_x <= {q_col[11:3], 3'b000};
          if (!r_solid) state <= S_EDGE;
          else if (fl[5] && was_down && !r_high) state <= S_STEP;          // EF_STEP, was on the ground, only the lowest row hit
          else state <= S_WALL;
        end
      S_STEP: begin                                         // is there room one tile higher?
        p_up  <= 1'b0;
        p_row <= top_y - $signed({6'b0, hh});
        p_col <= 12'(npx) - $signed({6'b0, hw});
        p_end <= 12'(npx) + $signed({6'b0, hw}) - 12'sd1;
        p_go  <= 1'b1;
        state <= S_STEP_W;
      end
      S_STEP_W:
        if (p_done) begin
          if (r_solid) state <= S_WALL;
          else begin
            y     <= {top_y[10:0], 5'b0};
            state <= S_EDGE;
          end
        end
      S_WALL: begin                                         // stop against the tile
        if (right) nx <= {11'(wall_x - $signed({6'b0, hw})), 5'd31};
        else       nx <= {11'(wall_x + 12'sd8 + $signed({6'b0, hw})), 5'd0};
        con[2] <= right;
        con[1] <= !right;
        vx     <= fl[4] ? -(vx0 >>> 1) : 10'sd0;
        state  <= S_EDGE;
      end
      S_EDGE: begin                                         // the ends of a map that does not wrap
        fr_wrap <= mt.wrap;
        map_w   <= {1'b0, mt.w, 3'b000} - $signed({6'b0, hw});
        state   <= S_EDGE2;
      end
      S_EDGE2: begin
        if (fl[3] && !fr_wrap) begin
          if (12'(npx) < $signed({6'b0, hw})) begin
            nx     <= {5'b0, hw, 5'd0};
            con[1] <= 1'b1;
            vx     <= fl[4] ? -(vx0 >>> 1) : 10'sd0;
          end else if (12'(npx) > map_w) begin
            nx     <= {map_w[10:0], 5'd31};
            con[2] <= 1'b1;
            vx     <= fl[4] ? -(vx0 >>> 1) : 10'sd0;
          end
        end
        ny    <= ysum < -17'sd32768 ? 16'sh8000 : ysum > 17'sh07FE0 ? 16'sh7FE0 : ysum[15:0];
        state <= S_DOWN;
      end
      S_DOWN: begin
        x     <= nx;
        p_up  <= 1'b0;
        p_row <= vy[9] ? 12'(npy) - $signed({6'b0, hh}) : 12'(npy);
        p_col <= 12'(npx) - $signed({6'b0, hw});
        p_end <= 12'(npx) + $signed({6'b0, hw}) - 12'sd1;
        if (fl[3]) begin
          p_go  <= 1'b1;
          state <= S_DOWN_W;
        end else begin
          y     <= ny;
          state <= S_FRIC;
        end
      end
      S_DOWN_W:
        if (p_done) begin
          y     <= ny;
          state <= S_MID;
          if (!vy[9]) begin
            if (r_solid || (r_plat && $signed({p_row[11:3], 3'b000}) >= 12'(py))) begin
              y      <= {p_row[10:3], 8'b0};
              con[0] <= 1'b1;
              vy     <= (fl[4] && vy > 10'sd32) ? -(vy >>> 1) : 10'sd0;
            end
          end else if (r_solid) begin
            y      <= {11'({p_row[11:3], 3'b000} + 12'sd8 + $signed({6'b0, hh})), 5'b0};
            con[3] <= 1'b1;
            vy     <= 10'sd0;
          end
        end
      S_MID: begin
        p_row <= 12'(py) - $signed({7'b0, hh[5:1]});
        p_col <= 12'(px);
        p_end <= 12'(px);
        p_go  <= 1'b1;
        state <= S_MID_W;
      end
      S_MID_W:
        if (p_done) begin
          con[4] <= r_tile >= water_lo && r_tile <= water_hi;
          con[5] <= r_tile >= ladder_lo && r_tile <= ladder_hi;
          state  <= S_FEET;
        end
      S_FEET: begin
        p_row <= 12'(py);
        p_go  <= 1'b1;
        state <= S_FEET_W;
      end
      S_FEET_W:
        if (p_done) begin
          under <= r_tile;
          state <= S_FRIC;
        end
      S_FRIC: begin
        if (con[0] && fric_on) begin
          if (vx > $signed({2'b0, fric}))       vx <= vx - $signed({2'b0, fric});
          else if (vx < -$signed({2'b0, fric})) vx <= vx + $signed({2'b0, fric});
          else                                  vx <= 10'sd0;
        end
        state <= S_WRITE;
        wk    <= '0;
      end

      // ---- write back, one word per clock
      S_WRITE: begin
        wk <= wk + 1'b1;
        case (wk)
          3'd0: begin
            ent_we <= 1'b1;
            ent_addr <= {e, 4'd9};
            ent_wdata <= ast;
            if (moved && fl[6] && vx != 10'sd0 && fl[7] != vx[9]) begin       // EF_AUTOFACE
              fl[7]    <= vx[9];
              fl_dirty <= 1'b1;
            end
          end
          3'd1: begin
            ent_we <= actl_dirty;
            ent_addr <= {e, 4'd8};
            ent_wdata <= actl;
          end
          3'd2: begin
            ent_we <= fl_dirty;
            ent_addr <= {e, 4'd4};
            ent_wdata <= fl;
          end
          3'd3: begin
            ent_we <= moved;
            ent_addr <= {e, 4'd0};
            ent_wdata <= x;
          end
          3'd4: begin
            ent_we <= moved;
            ent_addr <= {e, 4'd1};
            ent_wdata <= y;
          end
          3'd5: begin
            ent_we <= moved;
            ent_addr <= {e, 4'd2};
            ent_wdata <= 16'(vx);
          end
          3'd6: begin
            ent_we <= moved;
            ent_addr <= {e, 4'd3};
            ent_wdata <= 16'(vy);
          end
          default: begin
            ent_we <= moved;
            ent_addr <= {e, 4'd11};
            ent_wdata <= {under, con};
            box_w  <= {fl[9], map, px, py, hw, hh};         // EF_SENSE
            box_we <= 1'b1;
            state  <= S_NEXT;
          end
        endcase
      end
      S_NEXT: begin
        k   <= '0;
        kv1 <= 1'b0;
        kv2 <= 1'b0;
        wk  <= '0;
        e   <= e + 1'b1;
        ent_addr <= {e + 1'b1, word_of(4'd0)};
        if (e == 6'd63) state <= H_LOAD;
        else            state <= S_READ;
      end

      // ---- overlap matrix: entity e against all others
      H_LOAD: begin
        bi    <= box_r;
        map   <= box_r.map;
        hj    <= '0;
        hv1   <= 1'b0;
        hv2   <= 1'b0;
        hv3   <= 1'b0;
        state <= H_LOAD2;
      end
      H_LOAD2: begin
        hwrap <= mt.wrap;
        big   <= mt.w[7];
        state <= H_ROW;
      end
      H_ROW: begin                                          // one pair per clock, three stages
        hj  <= hj + 1'b1;
        bj  <= box_r;
        hj1 <= hj;
        hv1 <= 1'b1;
        if (hj == 6'd63) state <= H_TAIL;
      end
      default: begin                                        // H_TAIL
        hv1 <= 1'b0;
        if (!hv1 && !hv2 && !hv3) begin
          e <= e + 1'b1;
          if (e == 6'd63) begin
            state <= S_IDLE;
            busy  <= 1'b0;
          end else state <= H_LOAD;
        end
      end
    endcase

    if (state != H_LOAD) begin
      hv2 <= hv1;
      hv3 <= hv2;
    end
    hj2    <= hj1;
    hj3    <= hj2;
    dx     <= 12'(bi.x) - 12'(bj.x);
    dy     <= 12'(bi.y) - 12'(bj.y);
    near_m <= bi.on && bj.on && bi.map == bj.map && hj1 != e;
    sw     <= {1'b0, bi.hw} + {1'b0, bj.hw};
    bjh    <= bj.hh;
    near_x <= dxr < $signed({5'b0, sw}) && dxr + $signed({5'b0, sw}) > 12'sd0;
    near_y <= near_m && dy < $signed({6'b0, bi.hh}) && dy + $signed({6'b0, bjh}) > 12'sd0;
    if (hv3) begin
      if (hj3[3:0] != 4'd15) acc[hj3[3:0]] <= near_x && near_y;
      else begin
        hm_we <= 1'b1;
        hm_wa <= {e, hj3[5:4]};
        hm_wd <= {near_x && near_y, acc};
      end
    end

    if (rst) begin
      state  <= S_IDLE;
      busy   <= 1'b0;
      ent_we <= 1'b0;
      p_go   <= 1'b0;
      hm_we  <= 1'b0;
      box_we <= 1'b0;
    end
  end
  wire unused_e = &{1'b0, wm_rd[13:10]};
endmodule
`default_nettype wire
