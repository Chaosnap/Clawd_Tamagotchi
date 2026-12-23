// One row of the terminal at a time: what should be there (windows over pixels), what is there
// (the shadow), and which cells have to be sent. Also holds the WIN registers and TEXT.
//
// `go` first works out the six windows for this row (48 clocks), then a pipeline handles one
// column per clock. Afterwards the encoder looks at the result through rd_col.
`default_nettype none
module term_engine_row
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        go,
  input  logic [5:0]  row,           // 0..49; the other inputs stay as they are while busy
  output logic        busy,
  output logic        any,           // at least one cell has to be sent
  input  logic        visible,       // the row exists on the terminal
  input  logic [7:0]  last,          // last column that exists on the terminal
  input  logic        force_row,     // send the row whatever the shadow says,
  input  logic [7:0]  force_lt,      // columns below this one,
  input  logic [7:0]  force_ge,      // columns from this one on,
  input  logic [15:0] force_sty,     // text in these styles
  output logic [15:0] pair,          // and pixel pairs
  input  logic        pair_new,      // with a new colour (answer in the same clock)
  input  logic [5:0]  org_r,         // where the shadow keeps the top left cell of the view
  input  logic [7:0]  org_c,
  output logic [12:0] bb_addr,
  input  logic [15:0] bb_data,
  input  logic [7:0]  rd_col,
  output logic        rd_send,       // same clock
  output logic [17:0] rd_cell        // 4 clocks after rd_col
);
  localparam logic [17:0] UNKNOWN = {CK_NONE, 16'h0};
  localparam logic [7:0]  LASTCOL = 8'(COLS - 1);

  // ------------------------------------------------------------ windows and text
  // 0x19A0..0x19CF; the window number is bus.addr[5:3] with the top bit inverted
  logic        hit_w, hit_t, w1, t1;
  logic [15:0] win_r, win_q, txt_r, txt_q;
  logic [2:0]  wi, fld;
  logic [10:0] txt_addr;
  assign hit_w = bus.addr[15:7] == B_WIN[15:7] && (bus.addr[6:4] == 3'd2 || bus.addr[6:4] == 3'd3 || bus.addr[6:4] == 3'd4);
  assign hit_t = bus.addr[15:11] == B_TEXT[15:11];

  logic [5:0]  wra;
  lutram #(.W(16), .D(64)) u_winr (.clk, .we(bus.we && hit_w), .waddr(bus.addr[5:0]), .wdata(bus.wdata), .raddr(wra), .rdata(win_r));
  lutram #(.W(16), .D(64)) u_wine (.clk, .we(bus.we && hit_w), .waddr(bus.addr[5:0]), .wdata(bus.wdata), .raddr({~wi[2], wi[1:0], fld}), .rdata(win_q));
  ram_tdp #(.W(16), .D(2048)) u_text (.clk, .a_we(bus.we && hit_t), .a_addr(bus.addr[10:0]), .a_wdata(bus.wdata), .a_rdata(txt_r),
                                      .b_we(1'b0), .b_addr(txt_addr), .b_wdata(16'h0), .b_rdata(txt_q));

  logic [15:0] win_rr;
  logic        w2, t2;
  always_ff @(posedge clk) begin
    w1     <= bus.re && hit_w && !rst;
    t1     <= bus.re && hit_t && !rst;
    wra    <= bus.addr[5:0];
    w2     <= w1;
    t2     <= t1;
    win_rr <= win_r;
    rdata  <= w2 ? win_rr : t2 ? txt_r : 16'h0;
  end

  // ----------------------------------------------------------- windows in this row
  typedef enum logic [1:0] {S_IDLE, S_WIN, S_RUN, S_DRAIN} state_t;
  state_t             state;
  logic [2:0]         step;
  logic [15:0]        wq;
  logic               vis, inrow;
  logic signed [15:0] rel;
  logic [7:0]         wid;
  logic signed [9:0]  xs;
  logic signed [10:0] xe;
  logic [10:0]        base;
  (* use_dsp = "yes" *) logic [15:0] prod;
  logic [5:0]         on;
  logic [7:0]         lo [0:5], hi [0:5];
  logic               rb_we;
  logic [10:0]        rb_d, rb_q;
  logic [7:0]         c;                         // column that enters the pipeline
  logic               busy_pipe;

  always_comb
    case (step)
      3'd0:    fld = 3'd0;                       // ctl
      3'd1:    fld = 3'd2;                       // y
      3'd2:    fld = 3'd4;                       // h
      3'd3:    fld = 3'd3;                       // w
      3'd4:    fld = 3'd1;                       // x
      default: fld = 3'd5;                       // base
    endcase
  assign xe    = 11'(xs) + $signed({3'b000, wid});
  assign rb_we = state == S_WIN && step == 3'd7;
  assign rb_d  = base + prod[10:0] - {xs[9], xs};

  always_ff @(posedge clk) begin
    wq <= win_q;
    case (state)
      S_IDLE:
        if (go) begin
          state <= S_WIN;
          wi    <= '0;
          step  <= '0;
        end
      S_WIN: begin
        step <= step + 1'b1;
        case (step)
          3'd1: vis   <= wq[0];
          3'd2: rel   <= $signed({10'b0, row}) - $signed(wq);
          3'd3: inrow <= vis && !rel[15] && rel[14:8] == 7'd0 && rel[7:0] < wq[7:0];
          3'd4: begin
            wid  <= wq[7:0];
            prod <= rel[7:0] * wq[7:0];
          end
          3'd5: xs <= wq[9:0];
          3'd6: base <= wq[10:0];
          3'd7: begin
            on[wi] <= inrow && xs < 10'sd160 && xe > 11'sd0;
            lo[wi] <= xs[9] ? 8'd0 : xs[7:0];
            hi[wi] <= xe > 11'sd160 ? 8'd160 : xe[7:0];
            wi     <= wi + 1'b1;
            if (wi == 3'd5) begin
              state <= S_RUN;
              c     <= '0;
            end
          end
          default: ;
        endcase
      end
      S_RUN: begin
        c <= c + 1'b1;
        if (c == LASTCOL) state <= S_DRAIN;
      end
      default: if (!busy_pipe) state <= S_IDLE;
    endcase
    if (rst) state <= S_IDLE;
  end

  // ------------------------------------------------------------------ the pipeline
  // 1 window on top   2 text address   4 text and pixels   5 raw cell   6 pairs of wide glyphs
  // 7 comparison with the shadow   8 write back
  logic        v1, v2, v3, v4, v5, v6, v7, v8;
  logic [7:0]  c1, c2, c3, c4, c5, c6, c7, c8;
  logic        h1, h2, h3, h4;
  logic [2:0]  n1, n2, n3, n4;
  logic [5:0]  over;
  logic [2:0]  top;
  logic [15:0] bb4;
  logic [17:0] raw5, raw6, cell7, new8;
  logic [3:0]  own5, own6, own7;                 // {in a window, its number}
  logic        wide7;                            // the raw cell before this one was a wide glyph
  logic        we8, send8;
  logic [12:0] a5, a6, a7, a8, sh_base;
  logic [7:0]  sc4;
  logic [8:0]  wrap;
  logic [17:0] sh_q;
  logic [5:0]  sh_row;
  logic [7:0]  row5, sr5;
  logic        in_view;

  assign in_view   = row < 6'(VROWS);
  assign busy_pipe = v1 || v2 || v3 || v4 || v5 || v6 || v7 || v8;
  assign busy      = state != S_IDLE;
  assign row5      = {row, 2'b00} + {2'b00, row};
  assign sr5       = {sh_row, 2'b00} + {2'b00, sh_row};

  lutram #(.W(11), .D(8)) u_rb (.clk, .we(rb_we), .waddr(wi), .wdata(rb_d), .raddr(n1), .rdata(rb_q));

  always_comb begin
    top = '0;
    for (int i = 0; i < 6; i++) begin
      over[i] = on[i] && c >= lo[i] && c < hi[i];
      if (over[i]) top = 3'(i);
    end
  end

  // wide glyphs need both halves in the same window and on the terminal, otherwise a space stands there
  logic [17:0] fin;
  logic        wide6, pair_next, pair_prev;
  assign wide6     = raw6[17:16] == CK_GLYPH && raw6[15:12] != 4'd0;
  assign pair_next = v5 && raw5[17:16] == CK_CONT && own5 == own6 && c6 < last;
  assign pair_prev = v7 && wide7 && own7 == own6 && c6 <= last;
  always_comb begin
    fin = raw6;
    if (raw6[17:16] == CK_CONT)
      fin = pair_prev ? {CK_CONT, 16'h0} : {CK_GLYPH, 12'h020, raw6[3:0]};
    else if (wide6 && !pair_next) fin = {CK_GLYPH, 12'h020, raw6[3:0]};
  end

  logic must, there;
  assign pair  = cell7[15:0];
  assign there = visible && c7 <= last;
  assign must  = force_row || c7 < force_lt || c7 >= force_ge ||
                 (cell7[17:16] == CK_PIXEL && pair_new) || (cell7[17:16] == CK_GLYPH && force_sty[cell7[3:0]]);

  // the shadow keeps the 48 view rows as a ring in both directions, so scrolling moves nothing
  logic [7:0] cx;
  assign cx   = state == S_IDLE ? rd_col : c3;
  assign wrap = {1'b0, cx} + (in_view ? {1'b0, org_c} : 9'd0);

  always_ff @(posedge clk) begin
    sh_row  <= !in_view ? row : 7'(row) + 7'(org_r) >= 7'(VROWS) ? row + org_r - 6'(VROWS) : row + org_r;
    sh_base <= {sr5, 5'b0};

    v1 <= state == S_RUN;  c1 <= c;   h1 <= |over;  n1 <= top;
    bb_addr <= {row5, 5'b0} + 13'(c);
    v2 <= v1;  c2 <= c1;  h2 <= h1;  n2 <= n1;
    txt_addr <= rb_q + 11'(c1);
    v3 <= v2;  c3 <= c2;  h3 <= h2;  n3 <= n2;
    v4 <= v3;  c4 <= c3;  h4 <= h3;  n4 <= n3;
    bb4 <= bb_data;
    sc4 <= wrap >= 9'(COLS) ? 8'(wrap - 9'(COLS)) : wrap[7:0];

    v5   <= v4;  c5 <= c4;
    own5 <= {h4, n4};
    a5   <= sh_base + 13'(sc4);
    if (h4 && txt_q[11:0] != 12'd0) raw5 <= {txt_q[11:0] == 12'hFFF ? CK_CONT : CK_GLYPH, txt_q[11:0], txt_q[15:12]};
    else raw5 <= {CK_PIXEL, in_view ? bb4 : {2'd3, C_INK, 2'd3, C_INK}};

    v6 <= v5;  c6 <= c5;  a6 <= a5;  raw6 <= raw5;  own6 <= own5;
    v7 <= v6;  c7 <= c6;  a7 <= a6;  cell7 <= fin;  own7 <= own6;  wide7 <= wide6;

    v8    <= v7;  c8 <= c7;  a8 <= a7;
    new8  <= there ? cell7 : UNKNOWN;
    we8   <= v7 && sh_q != (there ? cell7 : UNKNOWN);
    send8 <= v7 && there && (must || sh_q != cell7);
    if (go) any <= 1'b0;
    else if (send8) any <= 1'b1;
    if (rst) {v1, v2, v3, v4, v5, v6, v7, v8} <= '0;
  end

  logic flag_q;
  lutram #(.W(1), .D(256)) u_flag (.clk, .we(v8), .waddr(c8), .wdata(send8), .raddr(rd_col), .rdata(flag_q));
  assign rd_send = flag_q;

  // two banks of 4096 x 18
  logic [17:0] q0, q1;
  logic [1:0]  bank;
  ram_sdp #(.W(18), .D(4096)) u_sh0 (.clk, .we(we8 && !a8[12]), .waddr(a8[11:0]), .wdata(new8), .raddr(a5[11:0]), .rdata(q0));
  ram_sdp #(.W(18), .D(4096)) u_sh1 (.clk, .we(we8 && a8[12]),  .waddr(a8[11:0]), .wdata(new8), .raddr(a5[11:0]), .rdata(q1));
  always_ff @(posedge clk) bank <= {bank[0], a5[12]};
  assign sh_q    = bank[1] ? q1 : q0;
  assign rd_cell = sh_q;

  wire unused_tr = &{1'b0, xs[8], prod[15:11]};
endmodule
`default_nettype wire
