// Paints the 160 x 96 back buffer in eleven passes: backdrop, tiles, sand, sprites, creatures, particles, light.
// HARDWARE.md section 12; tb/ref/compose.py is the reference model.
//
// Every generator (backdrop, blitter, plots of the engines) produces pix_t; one pipeline clips the pixels,
// fetches graphics and sub-palette and writes them. All of it writes light level 3, the lighting pass lowers it.
module compositor
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int GFX_K = 14            // graphics memory in units of 1024 x 32 bits
) (
  input  logic              clk,
  input  logic              rst,
  input  bus_t              bus,
  output logic [15:0]       rdata,
  input  logic              start,
  output logic              busy,
  input  logic [15:0]       tick_cnt,
  input  logic [31:0]       rng,
  output view_t             view,      // live camera registers
  output logic              wm_req,    // tile RAM client, see section 6
  output logic [13:0]       wm_addr,
  input  logic              wm_gnt,
  input  logic              wm_rvalid,
  input  logic [15:0]       wm_rd,
  output logic [3:0]        mt_id,     // map table, combinational
  input  mapdesc_t          mt,
  output logic [9:0]        ent_addr,  // entity RAM port B
  input  logic [15:0]       ent_rdata, // 2 clocks after ent_addr
  output logic              ca_draw,
  input  logic              ca_busy,
  input  plot_t             ca_plot,
  output logic              life_draw,
  input  logic              life_busy,
  input  plot_t             life_plot,
  output logic              part_draw,
  input  logic              part_busy,
  input  plot_t             part_plot,
  input  logic [12:0]       bb_addr,   // row*160 + column
  output logic [15:0]       bb_data,   // {top, bottom}, 2 clocks after bb_addr
  output logic signed [8:0] scroll_dx, // columns, valid from the end of a frame
  output logic signed [6:0] scroll_dy, // cell rows
  input  logic [11:0]       x_addr,    // spare bits of the picture memory, for the scripts, see compositor_gfx
  output logic [15:0]       x_data     // 3 clocks after x_addr
);
  // ==================================================================== registers
  logic               v_hit, l_hit, s_hit, h_hit;
  logic signed [11:0] r_camx, r_camy;
  logic [3:0]         r_map;
  logic [2:0]         r_mode;
  logic [15:0]        r_bga, r_bgb, r_bgc;
  logic [7:0]         r_stars;
  logic [8:0]         r_layers;
  logic [5:0]         r_ambient;
  logic [63:0]        unlit;
  assign v_hit = bus.addr[15:6] == B_VID[15:6];
  assign l_hit = bus.addr[15:5] == B_LIGHT[15:5];
  assign s_hit = bus.addr[15:9] == B_SUBPAL[15:9];
  assign h_hit = bus.addr[15:8] == B_HILLS[15:8];
  assign view  = {r_camx, r_camy, r_map};

  logic [4:0]  lit_a, ra1;
  logic [15:0] lit_q, lit_r, rq, tab_a, tab_b;
  logic [9:0]  tab_ba;
  logic        rv1, rl1, rt1, rt2, a5;
  lutram #(.W(16), .D(32)) u_lit  (.clk, .we(bus.we && l_hit), .waddr(bus.addr[4:0]), .wdata(bus.wdata), .raddr(lit_a), .rdata(lit_q));
  lutram #(.W(16), .D(32)) u_litr (.clk, .we(bus.we && l_hit), .waddr(bus.addr[4:0]), .wdata(bus.wdata), .raddr(ra1), .rdata(lit_r));
  // sub-palettes (0..511) and hills (512..767)
  ram_tdp #(.W(16), .D(1024), .INIT("vidtab.mem")) u_tab (
    .clk, .a_we(bus.we && (s_hit || h_hit)), .a_addr(s_hit ? {1'b0, bus.addr[8:0]} : {2'b10, bus.addr[7:0]}), .a_wdata(bus.wdata), .a_rdata(tab_a),
    .b_we(1'b0), .b_addr(tab_ba), .b_wdata(16'h0), .b_rdata(tab_b));

  always_ff @(posedge clk) begin
    ra1 <= bus.addr[4:0];
    a5  <= bus.addr[5];
    rv1 <= bus.re && v_hit && !rst;
    rl1 <= bus.re && l_hit && !rst;
    rt1 <= bus.re && (s_hit || h_hit) && !rst;
    rt2 <= rt1;
    rq  <= '0;
    if (rl1) rq <= lit_r;
    if (rv1 && !a5)
      case (ra1)
        5'h00: rq <= 16'(r_camx);
        5'h01: rq <= 16'(r_camy);
        5'h02: rq <= {12'b0, r_map};
        5'h03: rq <= {13'b0, r_mode};
        5'h04: rq <= r_bga;
        5'h05: rq <= r_bgb;
        5'h06: rq <= r_bgc;
        5'h07: rq <= {8'b0, r_stars};
        5'h09: rq <= {7'b0, r_layers};
        5'h0A: rq <= {10'b0, r_ambient};
        default: ;
      endcase
    rdata <= rq | (rt2 ? tab_a : 16'h0);
    if (bus.we)
      case (bus.addr)
        A_VID_CAMX:    r_camx    <= bus.wdata[11:0];
        A_VID_CAMY:    r_camy    <= {bus.wdata[11:1], 1'b0};
        A_VID_MAP:     r_map     <= bus.wdata[3:0];
        A_VID_BGMODE:  r_mode    <= bus.wdata[2:0];
        A_VID_BGA:     r_bga     <= bus.wdata;
        A_VID_BGB:     r_bgb     <= bus.wdata;
        A_VID_BGC:     r_bgc     <= bus.wdata;
        A_VID_STARS:   r_stars   <= bus.wdata[7:0];
        A_VID_LAYERS:  r_layers  <= bus.wdata[8:0];
        A_VID_AMBIENT: r_ambient <= bus.wdata[5:0];
        A_PAL_UNLIT0:  unlit[15:0]  <= bus.wdata;
        A_PAL_UNLIT1:  unlit[31:16] <= bus.wdata;
        A_PAL_UNLIT2:  unlit[47:32] <= bus.wdata;
        A_PAL_UNLIT3:  unlit[63:48] <= bus.wdata;
        default: ;
      endcase
    if (rst) begin
      r_camx    <= '0;
      r_camy    <= '0;
      r_map     <= '0;
      r_mode    <= '0;
      r_bga     <= '0;
      r_bgb     <= '0;
      r_bgc     <= '0;
      r_stars   <= '0;
      r_layers  <= 9'h1FF;
      r_ambient <= '0;
      unlit     <= {16'd61695, 16'd32768, 32'd0};
    end
  end

  // =================================================================== the frame
  typedef enum logic [3:0] {P_BACK, P_SKY, P_LAND, P_TILES, P_CA, P_MAIN, P_OVER, P_FRONT, P_LIFE, P_PART, P_LIGHT, P_HUD, P_END} pass_t;
  typedef enum logic [4:0] {
    C_IDLE, C_HINT, C_FOLD, C_GO, C_WAIT1, C_WAIT,
    E_READ, E_GEOM1, E_GEOM2, E_GEOM3, E_GEOM4, E_GEOM5, E_SHADOW, E_SPRITE, E_BLIT1, E_BLIT, E_NEXT,
    T_ROW, T_ROW2, T_CELL, T_REQ, T_DATA, T_DRAW, T_BLIT1, T_BLIT, T_NEXT
  } state_t;
  pass_t              pass;
  state_t             state;
  logic signed [11:0] cam_x, cam_y, old_x, old_y;
  logic [3:0]         map, old_map;
  logic               old_ok;
  logic [2:0]         mode;
  logic [15:0]        bga, bgb, bgc;
  logic [7:0]         stars;
  logic [8:0]         layers;
  logic [5:0]         ambient;
  logic signed [11:0] ddx, ddy, fold;
  logic               on;                  // is this pass wanted
  logic               sky_any;             // the SKY layer was not empty
  logic               quiet;               // nothing left on its way to the back buffer
  logic               back_go, back_busy, light_go, light_busy, blit_go, blit_busy;
  assign mt_id = map;
  assign fold  = $signed({1'b0, 11'(ddx[10:0] + {1'b0, mt.w, 2'b00}) & ({mt.w, 3'b000} - 11'd1)}) - $signed({2'b0, mt.w, 2'b00});

  always_comb
    case (pass)
      P_BACK:  on = 1'b1;
      P_SKY:   on = layers[3];
      P_LAND:  on = sky_any && layers[0] && mode == 3'(BG_SKY);
      P_TILES: on = layers[1];
      P_CA:    on = layers[2];
      P_MAIN:  on = layers[3];
      P_OVER:  on = layers[4];
      P_FRONT: on = layers[3];
      P_LIFE:  on = layers[5];
      P_PART:  on = layers[6];
      P_LIGHT: on = layers[7];
      P_HUD:   on = layers[8];
      default: on = 1'b0;
    endcase

  // screen x of something on a wrapping map: the shorter way round
  function automatic logic signed [11:0] around(input logic signed [11:0] x, input logic wrap, input logic [7:0] w);
    logic [10:0] m;
    m      = 11'(x + 12'sd176) & ({w, 3'b000} - 11'd1);
    around = wrap ? $signed({1'b0, m}) - 12'sd176 : x;
  endfunction

  // -------------------------------------------------------------- entities, tiles
  logic [5:0]         idx;
  logic [3:0]         n, word;
  logic [15:0]        flags, attr, gfx, shape, actl, ast, e_x, e_y, contact, pose;
  logic               visible, fixed_e;    // fixed_e: x and y are screen coordinates
  logic [3:0]         frame;
  logic [7:0]         dw;                  // width as drawn
  logic [6:0]         sh;                  // half the width of the shadow
  logic signed [11:0] raw, left_s, left_m, feet;
  logic [13:0]        base;
  logic [14:0]        mul_a;
  logic [7:0]         mul_b;
  logic [22:0]        mul_p;
  blit_t              blit;
  logic signed [9:0]  tx, ty;
  logic [4:0]         ti;
  logic [3:0]         tj;
  logic               t_in;
  logic [15:0]        tile;
  logic [1:0]         layer;
  assign fixed_e  = |(flags & 16'(EF_SCREEN));
  assign layer    = pass == P_SKY ? 2'(LAYER_SKY) : pass == P_MAIN ? 2'(LAYER_MAIN) : pass == P_FRONT ? 2'(LAYER_FRONT) : 2'(LAYER_HUD);
  assign visible  = |(flags & 16'(EF_ACTIVE)) && !(|(flags & 16'(EF_HIDE))) && attr[10:9] == layer && (fixed_e || attr[3:0] == map);
  assign ent_addr = {idx, word};
  always_comb
    case (n)                               // flags and attr first: most entities end there
      4'd0:    word = 4'd4;
      4'd1:    word = 4'd5;
      4'd2:    word = 4'd0;
      4'd3:    word = 4'd1;
      4'd4:    word = 4'd6;
      4'd5:    word = 4'd7;
      4'd6:    word = 4'd8;
      4'd7:    word = 4'd9;
      4'd8:    word = 4'd11;
      default: word = 4'd15;
    endcase
  assign tx   = 10'(cam_x >>> 3) + $signed({5'b0, ti});
  assign ty   = 10'(cam_y >>> 3) + $signed({6'b0, tj});
  assign t_in = !ty[9] && ty < $signed({3'b0, mt.h}) && (mt.wrap || (!tx[9] && tx < $signed({2'b0, mt.w})));

  always_ff @(posedge clk) begin
    back_go   <= 1'b0;
    light_go  <= 1'b0;
    blit_go   <= 1'b0;
    ca_draw   <= 1'b0;
    life_draw <= 1'b0;
    part_draw <= 1'b0;
    mul_p     <= mul_a * mul_b;
    case (state)
      C_IDLE: begin
        pass    <= P_BACK;
        sky_any <= 1'b0;
        if (start) begin
          busy    <= 1'b1;
          state   <= C_HINT;
          cam_x   <= r_camx;
          cam_y   <= r_camy;
          map     <= r_map;
          mode    <= r_layers[0] ? r_mode : 3'(BG_FLAT);
          bga     <= r_layers[0] ? r_bga : 16'd0;
          bgb     <= r_bgb;
          bgc     <= r_bgc;
          stars   <= r_stars;
          layers  <= r_layers;
          ambient <= r_ambient;
        end
      end
      // ---- how far the picture has moved, for the terminal
      C_HINT: begin
        ddx   <= cam_x - old_x;
        ddy   <= cam_y - old_y;
        state <= C_FOLD;
      end
      C_FOLD: begin
        if (mt.wrap) ddx <= fold;
        state <= C_GO;
      end

      // ---- one pass after the other
      C_GO: begin
        idx   <= '0;
        n     <= '0;
        ti    <= '0;
        tj    <= '0;
        state <= C_WAIT1;
        if (pass == P_END) begin
          state     <= C_IDLE;
          busy      <= 1'b0;
          scroll_dx <= '0;
          scroll_dy <= '0;
          if (old_ok && old_map == map && ddx <= 12'sd40 && ddx >= -12'sd40 && ddy <= 12'sd40 && ddy >= -12'sd40) begin
            scroll_dx <= ddx[8:0];
            scroll_dy <= ddy[7:1];
          end
          old_x   <= cam_x;
          old_y   <= cam_y;
          old_map <= map;
          old_ok  <= 1'b1;
        end else if (!on) begin
          pass  <= pass_t'(pass + 4'd1);
          state <= C_GO;
        end else
          case (pass)
            P_BACK, P_LAND:                 back_go <= 1'b1;
            P_TILES, P_OVER:                state <= T_ROW;
            P_CA:                           ca_draw <= 1'b1;
            P_LIFE:                         life_draw <= 1'b1;
            P_PART:                         part_draw <= 1'b1;
            P_LIGHT:                        light_go <= 1'b1;
            default:                        state <= E_READ;
          endcase
      end
      C_WAIT1: state <= C_WAIT;
      C_WAIT:
        if (quiet && !back_busy && !light_busy && !blit_busy && !(pass == P_CA && ca_busy) && !(pass == P_LIFE && life_busy) && !(pass == P_PART && part_busy)) begin
          pass  <= pass_t'(pass + 4'd1);
          state <= C_GO;
        end

      // ---- entities, each with its shadow
      E_READ: begin
        n <= n + 1'b1;
        case (n)
          4'd2:    flags   <= ent_rdata;
          4'd3:    attr    <= ent_rdata;
          4'd4:    e_x     <= ent_rdata;
          4'd5:    e_y     <= ent_rdata;
          4'd6:    gfx     <= ent_rdata;
          4'd7:    shape   <= ent_rdata;
          4'd8:    actl    <= ent_rdata;
          4'd9:    ast     <= ent_rdata;
          4'd10:   contact <= ent_rdata;
          default: pose    <= ent_rdata;
        endcase
        if (n == 4'd4 && !visible) state <= E_NEXT;
        if (n == 4'd11) state <= E_GEOM1;
      end
      E_GEOM1: begin
        if (pass == P_SKY) sky_any <= 1'b1;
        frame <= actl[6:5] == 2'(AM_HOLD) ? actl[11:8] : actl[7] ? 4'd0 : ast[3:0];
        mul_a <= {12'b0, shape[10:8]};
        mul_b <= shape[7:0];
        dw    <= |(flags & 16'(EF_RECT)) ? shape[15:8] : |(flags & 16'(EF_X2)) ? {1'b0, shape[10:8], 4'b0} : {2'b0, shape[10:8], 3'b0};
        feet  <= 12'($signed(e_y[15:5])) - (fixed_e ? 12'sd0 : cam_y);
        state <= E_GEOM2;
      end
      E_GEOM2: begin
        sh    <= 7'((10'(dw) + {1'b0, dw, 1'b0}) >> 3);
        state <= E_GEOM3;
      end
      E_GEOM3: begin                       // words per frame times frame number
        mul_a <= mul_p[14:0];
        mul_b <= {4'b0, frame};
        raw   <= 12'($signed(e_x[15:5])) - $signed({5'b0, sh}) - (fixed_e ? 12'sd0 : cam_x);
        state <= E_GEOM4;
      end
      E_GEOM4: begin
        left_s <= around(raw, mt.wrap && !fixed_e, mt.w);
        raw    <= 12'($signed(e_x[15:5])) - $signed({5'b0, dw[7:1]}) - (fixed_e ? 12'sd0 : cam_x);
        state  <= E_GEOM5;
      end
      E_GEOM5: begin
        left_m <= around(raw, mt.wrap && !fixed_e, mt.w);
        base   <= gfx[13:0] + mul_p[13:0];
        if (attr[11] && contact[0]) state <= E_SHADOW;
        else state <= E_SPRITE;
      end
      E_SHADOW: begin
        blit     <= '0;
        blit.rect  <= 1'b1;
        blit.rw    <= {sh, 1'b0};
        blit.h     <= 8'd1;
        blit.left  <= left_s;
        blit.feet  <= feet + 12'sd1;
        blit.ghost <= 1'b1;
        blit.gpar  <= !fixed_e && cam_x[0];
        blit_go    <= 1'b1;
        attr[11]   <= 1'b0;                // the sprite itself comes next
        state      <= E_BLIT1;
      end
      E_SPRITE: begin
        blit.base  <= base;
        blit.ww    <= shape[10:8];
        blit.h     <= shape[7:0];
        blit.pal   <= attr[8:4];
        blit.left  <= left_m;
        blit.feet  <= feet;
        blit.flipx <= |(flags & 16'(EF_FLIPX)) && !(|(flags & 16'(EF_RECT)));
        blit.flipy <= |(flags & 16'(EF_FLIPY)) && !(|(flags & 16'(EF_RECT)));
        blit.x2    <= |(flags & 16'(EF_X2)) && !(|(flags & 16'(EF_RECT)));
        blit.ghost <= |(flags & 16'(EF_GHOST));
        blit.gpar  <= !fixed_e && cam_x[0];
        blit.white <= |(flags & 16'(EF_WHITE));
        blit.rect  <= |(flags & 16'(EF_RECT));
        blit.color <= gfx[5:0];
        blit.rw    <= shape[15:8];
        blit.pose  <= pose;
        blit_go    <= 1'b1;
        contact[0] <= 1'b0;
        state      <= E_BLIT1;
      end
      E_BLIT1: state <= E_BLIT;
      E_BLIT:
        if (!blit_busy) begin
          if (contact[0]) state <= E_SPRITE;
          else state <= E_NEXT;
        end
      E_NEXT: begin
        n   <= '0;
        idx <= idx + 1'b1;
        if (idx == 6'd63) state <= C_WAIT;
        else state <= E_READ;
      end

      // ---- 21 x 13 tiles
      T_ROW: begin
        mul_a <= {5'b0, ty};
        mul_b <= mt.w;
        state <= T_ROW2;
      end
      T_ROW2: state <= T_CELL;
      T_CELL: begin
        wm_addr <= mt.base + mul_p[13:0] + {6'b0, mt.wrap ? tx[7:0] & (mt.w - 8'd1) : tx[7:0]};
        wm_req  <= t_in;
        if (t_in) state <= T_REQ;
        else state <= T_NEXT;
      end
      T_REQ:
        if (wm_gnt) begin
          wm_req <= 1'b0;
          state  <= T_DATA;
        end
      T_DATA:
        if (wm_rvalid) begin
          tile  <= wm_rd;
          state <= T_DRAW;
        end
      T_DRAW: begin
        blit      <= '0;
        blit.base <= {1'b0, tile[9:0], 3'b0};
        blit.ww   <= 3'd1;
        blit.h    <= 8'd8;
        blit.pal  <= {1'b0, tile[13:10]};
        blit.left <= $signed({4'b0, ti, 3'b0}) - $signed({9'b0, cam_x[2:0]});
        blit.feet <= $signed({5'b0, tj, 3'b0}) - $signed({9'b0, cam_y[2:0]}) + 12'sd8;
        if (tile[9:0] != 10'd0 && (tile[15:14] == 2'(TA_FRONT)) == (pass == P_OVER)) begin
          blit_go <= 1'b1;
          state   <= T_BLIT1;
        end else state <= T_NEXT;
      end
      T_BLIT1: state <= T_BLIT;
      T_BLIT: if (!blit_busy) state <= T_NEXT;
      T_NEXT: begin
        ti    <= ti + 1'b1;
        state <= T_CELL;
        if (ti == 5'd20) begin
          ti    <= '0;
          tj    <= tj + 1'b1;
          state <= T_ROW;
          if (tj == 4'd12) state <= C_WAIT;
        end
      end
      default: state <= C_IDLE;
    endcase
    if (rst) begin
      state     <= C_IDLE;
      busy      <= 1'b0;
      wm_req    <= 1'b0;
      old_ok    <= 1'b0;
      scroll_dx <= '0;
      scroll_dy <= '0;
    end
  end

  // =================================================================== generators
  pix_t        back_pix, blit_pix;
  logic [7:0]  hill_a;
  compositor_back u_back (.clk, .rst, .go(back_go), .land(pass == P_LAND), .busy(back_busy), .mode, .bga, .bgb, .bgc, .stars, .cam_x, .cam_y,
                          .hill_a, .hill_q(tab_b), .pix(back_pix));
  compositor_blit u_blit (.clk, .rst, .go(blit_go), .busy(blit_busy), .b(blit), .pix(blit_pix));

  plot_t              plot, plot1;
  always_comb begin
    plot = part_plot;
    if (pass == P_CA) plot = ca_plot;
    if (pass == P_LIFE) plot = life_plot;
    plot.valid = (pass == P_CA && ca_plot.valid) || (pass == P_LIFE && life_plot.valid) || (pass == P_PART && part_plot.valid);
  end

  // =============================================== from pixels to the back buffer
  //   p0 clip, graphics address   p1 p2 (ROM)   p3 pixel value   p4 colour address   p5 (RAM)   p6 colour   p7 write
  pix_t        p0;
  logic [6:1]  pv;                          // valid at p1..p6
  logic        tex [1:6], opaque0 [1:6], white [1:6];
  logic [2:0]  nib [1:3];
  logic [4:0]  pal [1:4];
  logic [7:0]  px [1:2];
  logic [5:0]  fc [1:6];
  logic [6:0]  py [1:6];
  logic [12:0] pa [2:6];
  logic [31:0] gfx_q;
  logic [3:0]  v4;
  logic        zero5, zero6;
  logic [12:0] w_addr;
  logic        w_odd, w_en;
  logic [5:0]  w_col;
  logic [3:0]  idle_n;
  logic        feeding;
  compositor_gfx #(.KWORDS(GFX_K)) u_gfx (.clk, .addr(p0.row), .data(gfx_q), .x_addr, .x_data);
  assign feeding = back_pix.valid || blit_pix.valid || plot.valid || plot1.valid || p0.valid;
  assign quiet   = !feeding && idle_n == 4'd0;
  assign tab_ba  = back_busy && mode == 3'(BG_SKY) ? {2'b10, hill_a} : {1'b0, pal[4], v4};

  always_ff @(posedge clk) begin
    plot1 <= {plot.valid, plot.x - cam_x, plot.y - cam_y, plot.color};
    if (back_pix.valid) p0 <= back_pix;
    else if (blit_pix.valid) p0 <= blit_pix;
    else p0 <= {plot1.valid, 1'b0, 1'b0, 1'b0, 14'd0, 3'd0, 5'd0, around(plot1.x, mt.wrap, mt.w), plot1.y, plot1.color};
    if (feeding) idle_n <= 4'd9;
    else if (idle_n != 4'd0) idle_n <= idle_n - 1'b1;

    pv[1]  <= p0.valid && p0.x >= 12'sd0 && p0.x < 12'sd160 && p0.y >= 12'sd0 && p0.y < 12'sd96;
    pv[2]  <= pv[1];
    pv[3]  <= pv[2];
    pv[4]  <= pv[3];
    pv[5]  <= pv[4] && !(tex[4] && v4 == 4'd0 && !opaque0[4]);
    pv[6]  <= pv[5];
    nib[1] <= p0.nib;
    pal[1] <= p0.pal;
    px[1]  <= p0.x[7:0];
    py[1]  <= p0.y[6:0];
    tex[1] <= p0.tex;
    white[1]   <= p0.white;
    opaque0[1] <= p0.solid;
    fc[1]  <= p0.color;
    for (int i = 2; i <= 6; i++) begin
      tex[i]     <= tex[i-1];
      white[i]   <= white[i-1];
      opaque0[i] <= opaque0[i-1];
      fc[i]      <= fc[i-1];
      py[i]      <= py[i-1];
    end
    nib[2] <= nib[1];
    nib[3] <= nib[2];
    for (int i = 2; i <= 4; i++) pal[i] <= pal[i-1];
    px[2]  <= px[1];
    pa[2]  <= {py[1][6:1], 7'b0} + {2'b0, py[1][6:1], 5'b0};
    pa[3]  <= pa[2] + {5'b0, px[2]};
    for (int i = 4; i <= 6; i++) pa[i] <= pa[i-1];
    v4     <= 4'(gfx_q >> {~nib[3], 2'b00});
    zero5  <= v4 == 4'd0;
    zero6  <= zero5;
    // p6 -> write port
    w_en   <= pv[6];
    w_addr <= pa[6];
    w_odd  <= py[6][0];
    w_col  <= tex[6] && zero6 ? 6'd0 : white[6] ? C_WHITE : tex[6] ? tab_b[5:0] : fc[6];
    if (rst) begin
      pv          <= '0;
      w_en        <= 1'b0;
      p0.valid    <= 1'b0;
      plot1.valid <= 1'b0;
      idle_n      <= '0;
    end
  end

  // ================================================================= back buffer
  logic        l_we;
  logic [12:0] l_ra, l_wa, bb_ra;
  logic [15:0] l_wd;
  compositor_light u_light (.clk, .rst, .go(light_go), .busy(light_busy), .cam_x, .cam_y, .mt, .ambient, .unlit, .tick_cnt, .reg_a(lit_a), .reg_q(lit_q),
                            .rd_a(l_ra), .rd_q(bb_data), .we(l_we), .wr_a(l_wa), .wr_d(l_wd));
  assign bb_ra = busy ? l_ra : bb_addr;
  ram_sdp #(.W(8), .D(8192), .LAT(2)) u_even (.clk, .we(l_we || (w_en && !w_odd)), .waddr(l_we ? l_wa : w_addr), .wdata(l_we ? l_wd[15:8] : {2'b11, w_col}),
                                              .raddr(bb_ra), .rdata(bb_data[15:8]));
  ram_sdp #(.W(8), .D(8192), .LAT(2)) u_odd  (.clk, .we(l_we || (w_en && w_odd)), .waddr(l_we ? l_wa : w_addr), .wdata(l_we ? l_wd[7:0] : {2'b11, w_col}),
                                              .raddr(bb_ra), .rdata(bb_data[7:0]));
  wire unused_c = &{1'b0, rng, tab_b[15:6], mul_p[22:15], actl[15:12], actl[4:0], ast[15:4], contact[15:1], e_x[4:0], e_y[4:0], gfx[15:14], ddx[11:9], ddy[11:8], ddy[0],
                    opaque0[5], opaque0[6], attr[15:12]};
endmodule
