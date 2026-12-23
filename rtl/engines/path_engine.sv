// Flow fields: breadth-first search over a 32 x 32 window of the tile map, two (or four) fields, double buffered.
// HARDWARE.md section 11; tb/ref/flow.py is the reference model. A field takes about 12 000 clocks.
`default_nettype none
module path_engine
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int FIELDS = 2         // 2 or 4, one RAMB36 per two fields
) (
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  output logic        wm_req,    // tile RAM client, see section 6
  output logic [13:0] wm_addr,
  input  logic        wm_gnt,
  input  logic        wm_rvalid,
  input  logic [15:0] wm_rd,
  output logic [3:0]  mt_id,     // map table, combinational
  input  mapdesc_t    mt
);
  localparam int FB = $clog2(FIELDS);
  // ------------------------------------------------------------------- registers
  logic        hit, fhit, c_wr;
  logic [3:0]  ba, ra1, cfg_a;
  logic [15:0] cfg_q, cfg_r, rq;
  logic        r1, f1, f2;
  logic [FIELDS-1:0] pend, act, valid, work;
  logic [8:0]  fq;
  logic [9:0]  lad_lo, lad_hi;
  assign hit  = bus.addr[15:5] == B_PATH[15:5] && !bus.addr[4];
  assign fhit = bus.addr[15:12] == B_PFIELD[15:12];
  assign ba   = bus.addr[3:0];
  assign c_wr = bus.we && hit;
  lutram #(.W(16), .D(16)) u_cfg  (.clk, .we(c_wr), .waddr(ba), .wdata(bus.wdata), .raddr(cfg_a), .rdata(cfg_q));
  lutram #(.W(16), .D(16)) u_cfgr (.clk, .we(c_wr), .waddr(ba), .wdata(bus.wdata), .raddr(ra1), .rdata(cfg_r));

  // --------------------------------------------------------------------- the fields
  logic        f_we;
  logic [9:0]  f_wa;
  logic [8:0]  f_wd;
  logic [FB-1:0] f;                          // field being computed
  ram_sdp #(.W(9), .D(FIELDS * 2048), .LAT(2)) u_field (.clk, .we(f_we), .waddr({!act[f], f, f_wa}), .wdata(f_wd),
                                               .raddr({act[bus.addr[10 +: FB]], bus.addr[0 +: 10 + FB]}), .rdata(fq));

  always_ff @(posedge clk) begin
    ra1   <= ba;
    r1    <= bus.re && hit && !rst;
    f1    <= bus.re && fhit && !rst;
    f2    <= f1;
    rq    <= !r1 ? 16'h0 : ra1[1:0] == 2'd3 ? {14'b0, valid[ra1[2 +: FB]], pend[ra1[2 +: FB]] || work[ra1[2 +: FB]]} : cfg_r;
    rdata <= rq | (f2 ? {7'b0, fq} : 16'h0);
    if (bus.we && bus.addr == A_SYS_LADDER_LO) lad_lo <= bus.wdata[9:0];
    if (bus.we && bus.addr == A_SYS_LADDER_HI) lad_hi <= bus.wdata[9:0];
    if (rst) begin
      lad_lo <= 10'd1023;
      lad_hi <= 10'd0;
    end
  end

  // ------------------------------------------- open cells not yet reached, and the queue
  logic        o_we, o_wd, o_q;
  logic [9:0]  o_wa, o_ra;
  logic        push;
  logic [7:0]  wp, rp;
  logic [15:0] q_wd, q_q;                    // {steps, row, column}
  lutram #(.W(1), .D(1024)) u_open (.clk, .we(o_we), .waddr(o_wa), .wdata(o_wd), .raddr(o_ra), .rdata(o_q));
  lutram #(.W(16), .D(256)) u_queue (.clk, .we(push), .waddr(wp), .wdata(q_wd), .raddr(rp), .rdata(q_q));

  // ----------------------------------------------------------------- the search
  typedef enum logic [3:0] {S_IDLE, S_TGT, S_ORG, S_CTL, S_ROW, S_ROW2, S_CELL, S_REQ, S_DATA, S_PUT, S_SEED, S_SEED2, S_POP, S_NEAR, S_FLIP} state_t;
  state_t             state;
  logic [FB-1:0]      turn;                  // round robin
  logic [15:0]        tgt, org;
  logic [3:0]         map;
  logic [1:0]         mode;                  // 0 fly, 1 walk, 2 dig
  logic [5:0]         y;                     // row of the window, the two below it included
  logic [4:0]         x;
  logic [31:0]        cur, sup1, sup2;       // tiles that carry weight, in this row and the two below
  logic [8:0]         ty;                    // map row
  logic [8:0]         wx;                    // map column
  logic [15:0]        m_p;
  logic               row_ok, gone, solid, holds, ladder, open;   // gone: outside the map
  logic [8:0]         rel_x, rel_y;
  logic [4:0]         cx, cy, nx, ny;        // cell taken from the queue, its neighbour
  logic [5:0]         steps, steps1;
  logic [1:0]         k;
  logic               in_win, found, seed;
  assign mt_id = map;
  assign cfg_a = {2'(f), state == S_ORG ? 2'd1 : state == S_CTL ? 2'd2 : 2'd0};
  assign wx    = {1'b0, org[7:0]} + {4'b0, x};
  assign open  = mode == 2'd2 || (!solid && (mode == 2'd0 || ladder || sup1[x] || sup2[x]));
  assign seed   = state == S_SEED2 && rel_x[8:5] == 4'd0 && rel_y[8:5] == 4'd0;
  assign steps1 = steps == 6'd63 ? 6'd63 : steps + 6'd1;

  always_comb begin
    nx     = cx;
    ny     = cy;
    in_win = 1'b1;
    case (k)
      2'd0:    begin nx = cx - 1'b1; in_win = cx != 5'd0; end
      2'd1:    begin nx = cx + 1'b1; in_win = cx != 5'd31; end
      2'd2:    begin ny = cy - 1'b1; in_win = cy != 5'd0; end
      default: begin ny = cy + 1'b1; in_win = cy != 5'd31; end
    endcase
    o_ra  = {ny, nx};
    found = state == S_NEAR && in_win && o_q;
    // the open map: written row by row, then cleared cell by cell as the search arrives
    o_we  = found || (state == S_PUT && !y[5]) || seed;
    o_wa  = state == S_PUT ? {y[4:0], x} : state == S_SEED2 ? {rel_y[4:0], rel_x[4:0]} : {ny, nx};
    o_wd  = state == S_PUT && open && !gone;
    f_we  = o_we;
    f_wa  = o_wa;
    f_wd  = '0;
    if (state == S_SEED2) f_wd = {6'd0, 3'(PD_HERE)};
    if (found) f_wd = {steps1, k == 2'd0 ? 3'(PD_RIGHT) : k == 2'd1 ? 3'(PD_LEFT) : k == 2'd2 ? 3'(PD_DOWN) : 3'(PD_UP)};
    push  = found || seed;
    q_wd  = state == S_SEED2 ? {6'd0, rel_y[4:0], rel_x[4:0]} : {steps1, ny, nx};
  end

  always_ff @(posedge clk) begin
    if (c_wr && ba[1:0] == 2'd2 && bus.wdata[15]) pend[ba[2 +: FB]] <= 1'b1;
    if (push) wp <= wp + 1'b1;
    m_p <= ty * {1'b0, mt.w};
    case (state)
      S_IDLE: begin
        turn <= turn + 1'b1;
        work <= '0;
        if (pend[turn]) begin
          f          <= turn;
          work[turn] <= 1'b1;
          pend[turn] <= c_wr && ba == {2'(turn), 2'd2} && bus.wdata[15];
          state      <= S_TGT;
        end
      end
      S_TGT: begin
        tgt   <= cfg_q;
        state <= S_ORG;
      end
      S_ORG: begin
        org   <= cfg_q;
        state <= S_CTL;
      end
      S_CTL: begin
        map   <= cfg_q[3:0];
        mode  <= cfg_q[5:4];
        y     <= 6'd33;                      // from the bottom up: a cell needs to know the two below it
        x     <= '0;
        cur   <= '0;
        sup1  <= '0;
        sup2  <= '0;
        wp    <= '0;
        rp    <= '0;
        state <= S_ROW;
      end

      // ---- which cells are open
      S_ROW: begin
        ty    <= {1'b0, org[15:8]} + {3'b0, y};
        state <= S_ROW2;
      end
      S_ROW2: begin
        row_ok <= ty < {2'b0, mt.h};
        state  <= S_CELL;
      end
      S_CELL: begin
        wm_addr <= mt.base + m_p[13:0] + {5'b0, mt.wrap ? wx & ({1'b0, mt.w} - 9'd1) : wx};
        solid   <= 1'b0;
        holds   <= 1'b0;
        ladder  <= 1'b0;
        gone    <= 1'b1;
        if (!row_ok || (!mt.wrap && wx >= {1'b0, mt.w})) state <= S_PUT;
        else begin
          gone   <= 1'b0;
          wm_req <= 1'b1;
          state  <= S_REQ;
        end
      end
      S_REQ:
        if (wm_gnt) begin
          wm_req <= 1'b0;
          state  <= S_DATA;
        end
      S_DATA:
        if (wm_rvalid) begin
          solid  <= wm_rd[15:14] == TA_SOLID[1:0];
          holds  <= wm_rd[15:14] == TA_SOLID[1:0] || wm_rd[15:14] == TA_PLATFORM[1:0];
          ladder <= wm_rd[9:0] >= lad_lo && wm_rd[9:0] <= lad_hi;
          state  <= S_PUT;
        end
      S_PUT: begin
        cur[x] <= holds;
        x      <= x + 1'b1;
        state  <= S_CELL;
        if (x == 5'd31) begin
          y     <= y - 1'b1;
          sup1  <= {holds, cur[30:0]};
          sup2  <= sup1;
          state <= S_ROW;
          if (y == 6'd0) state <= S_SEED;
        end
      end

      // ---- the search itself
      S_SEED: begin
        rel_x <= mt.wrap ? {1'b0, (tgt[7:0] - org[7:0]) & (mt.w - 8'd1)} : {1'b0, tgt[7:0]} - {1'b0, org[7:0]};
        rel_y <= {1'b0, tgt[15:8]} - {1'b0, org[15:8]};
        state <= S_SEED2;
      end
      S_SEED2: state <= S_POP;               // the target opens the queue, even if it hangs in the air
      S_POP: begin
        {steps, cy, cx} <= q_q;
        k     <= '0;
        rp    <= rp + 1'b1;
        state <= S_NEAR;
        if (rp == wp) state <= S_FLIP;
      end
      S_NEAR: begin
        k <= k + 1'b1;
        if (k == 2'd3) state <= S_POP;
      end
      S_FLIP: begin
        act[f]   <= !act[f];
        valid[f] <= 1'b1;
        state    <= S_IDLE;
      end
      default: state <= S_IDLE;
    endcase
    if (rst) begin
      state  <= S_IDLE;
      turn   <= '0;
      pend   <= '0;
      act    <= '0;
      valid  <= '0;
      work   <= '0;
      wm_req <= 1'b0;
    end
  end
  wire unused_p = &{1'b0, wm_rd[13:10], m_p[15:14], cur[31]};
endmodule
`default_nettype wire
