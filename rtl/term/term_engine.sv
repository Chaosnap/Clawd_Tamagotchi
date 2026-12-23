// Tells the terminal what to show, in as few bytes as possible. HARDWARE.md section 14.
//
// A frame: walk through the palette and send the colours that have changed, let the terminal scroll
// its own content, then row by row compare (term_engine_row) and send the cells that differ.
// Between frames it opens and closes sessions and asks the terminal whether it is still there.
`default_nettype none
module term_engine
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic              clk,
  input  logic              rst,
  input  bus_t              bus,
  output logic [15:0]       rdata,
  input  logic              start,
  output logic              busy,          // scanning or sending, or the transmitter still has much to do
  input  logic signed [8:0] scroll_dx,
  input  logic signed [6:0] scroll_dy,
  input  logic              redraw,        // pulses, remembered until served
  input  logic              resync,
  input  logic              detach,
  input  logic              heartbeat,
  input  logic              present,
  input  logic              direct,
  input  logic [8:0]        cols,
  input  logic [7:0]        rows,
  output logic [12:0]       bb_addr,
  input  logic [15:0]       bb_data,       // 2 clocks after bb_addr
  output logic [7:0]        pal_addr,
  input  logic [23:0]       pal_rgb,       // 2 clocks after pal_addr
  input  logic              pal_dirty,
  input  logic              pal_diff,
  output logic              pal_ack,
  output logic [7:0]        tx_data,
  output logic              tx_valid,
  input  logic              tx_ready,
  input  logic              tx_low,        // the transmit buffer is nearly empty
  output logic [13:0]       dirty_cells,   // cells sent in the last frame
  output logic              frame_done     // pulse after a frame that sent something
);
  typedef enum logic [4:0] {
    S_IDLE, S_BEGIN,
    S_PAL, S_ACK, S_PALNEXT, S_PALEND, S_STYLE,
    S_SCROLL, S_HOME, S_MOVE, S_REGION, S_ROLL,
    S_ROW, S_BUILD, S_NEXTROW,
    S_FIND, S_READ, S_JOIN, S_FLUSH, S_GO, S_SGR, S_RGB, S_GLYPH, S_STEP, S_ROWEND,
    S_CLOSE, S_DONE
  } state_t;
  state_t      state, back;
  logic [2:0]  w;                          // waits for memories

  // -------------------------------------------------------------- the speaker
  // The palette is stored under index ^ 0xC0: fully lit colours get short numbers, the first 16 of
  // them even the two-digit codes 30..37 and 90..97.
  logic        go, say_busy, ready, lead, in_frame, opened;
  say_t        text;
  logic [8:0]  arg_a, arg_b;
  logic [15:0] last_cp;                    // the glyph printed last; REP repeats it
  assign ready = !go && !say_busy;
  assign lead  = in_frame && !opened && text != SAY_BEAT;
  term_engine_say u_say (.clk, .rst, .go, .text, .lead, .a(arg_a), .b(arg_b), .rgb(pal_rgb), .cp(last_cp),
                         .busy(say_busy), .tx_data, .tx_valid, .tx_ready);

  // ------------------------------------------------------------- text styles
  logic        hit_s, s1;
  logic [15:0] sty_old, sty_q, sr1, sr2, sr3, rd_row;
  logic [3:0]  sty_a;
  logic [15:0] sty_wr, sty_new;            // styles changed since the last frame, and those this frame sees
  assign hit_s = bus.addr[15:4] == B_TSTYLE[15:4];
  lutram #(.W(16), .D(16)) u_styb (.clk, .we(bus.we && hit_s), .waddr(bus.addr[3:0]), .wdata(bus.wdata), .raddr(bus.addr[3:0]), .rdata(sty_old));
  lutram #(.W(16), .D(16)) u_stye (.clk, .we(bus.we && hit_s), .waddr(bus.addr[3:0]), .wdata(bus.wdata), .raddr(sty_a), .rdata(sty_q));
  always_ff @(posedge clk) begin
    s1  <= bus.re && hit_s && !rst;
    sr1 <= sty_old;
    sr2 <= s1 ? sr1 : 16'h0;
    sr3 <= sr2;
  end
  assign rdata = rd_row | sr3;

  // -------------------------------------------------------- one row at a time
  logic        row_go, row_busy, row_any, force_row, rd_send, narrow, scrub, deep, force_all;
  logic [5:0]  r, last_r, rows_lt, rows_ge, scrub_row, org_r;
  logic [7:0]  c, last_c, force_lt, force_ge, org_c;
  logic [15:0] pair;
  logic [17:0] cell_q;
  logic        pair_new;
  assign force_row = force_all || (scrub && r == scrub_row) || (r < 6'(VROWS) && (r < rows_lt || r >= rows_ge));
  term_engine_row u_row (
    .clk, .rst, .bus, .rdata(rd_row), .go(row_go), .row(r), .busy(row_busy), .any(row_any),
    .visible(r <= last_r), .last(last_c), .force_row, .force_lt, .force_ge, .force_sty(sty_new), .pair, .pair_new,
    .org_r, .org_c, .bb_addr, .bb_data, .rd_col(c), .rd_send, .rd_cell(cell_q));

  // direct colours only: palette entries that got a new colour in this frame
  logic        mask_we, mask_d, mask_a, mask_b, want;
  logic [15:0] ma;
  assign want     = force_all || pal_dirty || (deep && pal_diff) || (scrub && pal_addr[7:3] == scrub_row[4:0]);
  assign mask_we  = state == S_PAL && w == 3'd2;
  assign mask_d   = want && direct_q;
  assign ma       = state == S_STYLE ? sty_q : pair;
  assign pair_new = mask_a || mask_b;
  lutram #(.W(1), .D(256)) u_maska (.clk, .we(mask_we), .waddr(pal_addr), .wdata(mask_d), .raddr(ma[15:8]), .rdata(mask_a));
  lutram #(.W(1), .D(256)) u_maskb (.clk, .we(mask_we), .waddr(pal_addr), .wdata(mask_d), .raddr(ma[7:0]),  .rdata(mask_b));

  // ------------------------------------------------------- the cheapest way to draw a cell
  // x is the upper pixel or the background, y the lower pixel or the text colour.
  logic        is_none, is_text, is_blank, wide, cwide;
  logic        f_ok, b_ok;                 // the terminal's colours are known ...
  logic [7:0]  f, b, x, y, nf, nb;         // ... and are f and b
  logic        fx, fy, bx, by, low, setf, setb;
  logic [15:0] cp, cpt;                    // glyph of this cell
  logic [11:0] code;
  logic [9:0]  cpt_a;
  assign code  = cell_q[15:4];
  assign cwide = cell_q[17:16] == CK_GLYPH && code[11:8] != 4'd0;
  assign cpt_a = 10'(code - 12'd128);
  assign sty_a = state == S_STYLE ? c[3:0] : cell_q[3:0];
  ram_sdp #(.W(16), .D(1024), .STYLE("distributed"), .INIT("cptable.mem")) u_cpt (.clk, .we(1'b0), .waddr(10'd0), .wdata(16'h0), .raddr(cpt_a), .rdata(cpt));
  assign fx  = f_ok && f == x;
  assign fy  = f_ok && f == y;
  assign bx  = b_ok && b == x;
  assign by  = b_ok && b == y;
  assign low = is_text || (!is_blank && ((fy && !by) || (!fx && !fy && bx)));   // y is the foreground

  // ------------------------------------------------------------ cursor and runs
  logic        pos_ok, adj, edge_c, use_rep, more_f;
  logic [5:0]  pos_r;
  logic [7:0]  pos_c, run;                 // the column after everything printed, `run` repeats included
  assign adj     = pos_ok && pos_r == r && pos_c == c;
  assign edge_c  = narrow && pos_c == last_c + 8'd1;      // behind the last column of the terminal
  assign use_rep = last_cp < 16'h0080 ? run > 8'd4 : last_cp < 16'h0800 ? run > 8'd2 : run > 8'd1;

  // codes for SGR: index ^ 0xC0, below 16 the short form
  function automatic logic [8:0] sgr(input logic [7:0] n, input logic bg);
    logic [7:0] i;
    i   = n ^ 8'hC0;
    sgr = i[7:4] != 4'd0 ? {1'b0, i} : {1'b0, i} + (i[3] ? 9'd82 : 9'd30) + (bg ? 9'd10 : 9'd0);
  endfunction
  logic long_f, long_b;
  assign long_f = nf[7:4] != 4'hC;
  assign long_b = nb[7:4] != 4'hC;

  // ----------------------------------------------------------------- the session
  logic        start_p, detach_p, resync_p, beat_p, force_p, direct_q, osc;
  logic [5:0]  frame_no, i;
  logic [8:0]  ox;
  logic [7:0]  oy;
  logic [7:0]  nx;                         // columns and rows to scroll
  logic [5:0]  ny;
  logic [13:0] cells;
  logic        left_w;                     // moving right inside a terminal that is wider than the view
  assign busy   = state != S_IDLE || start_p || !tx_low;
  assign nx     = scroll_dx[8] ? 8'(-scroll_dx) : scroll_dx[7:0];
  assign ny     = scroll_dy[6] ? 6'(-scroll_dy) : scroll_dy[5:0];
  assign left_w = scroll_dx[8] && !narrow;
  // new origin of the shadow, before it is brought back into the ring
  logic signed [8:0] turn_c;
  logic signed [7:0] turn_r;
  assign turn_c = $signed({1'b0, org_c}) + scroll_dx;
  assign turn_r = $signed({2'b00, org_r}) + 8'(scroll_dy);

  always_ff @(posedge clk) begin
    go         <= 1'b0;
    row_go     <= 1'b0;
    pal_ack    <= 1'b0;
    frame_done <= 1'b0;
    w          <= w + 1'b1;
    if (go && lead) opened <= 1'b1;

    case (state)
      // ---------------------------------------------------------- between frames
      S_IDLE:
        if (ready) begin
          if (detach_p) begin
            detach_p <= 1'b0;
            force_p  <= 1'b1;
            go       <= 1'b1;
            text     <= SAY_DETACH;
          end else if (resync_p) begin
            resync_p <= 1'b0;
            force_p  <= 1'b1;
            f_ok     <= 1'b0;
            b_ok     <= 1'b0;
            go       <= 1'b1;
            text     <= SAY_INIT;
          end else if (beat_p) begin
            beat_p   <= 1'b0;
            go       <= 1'b1;
            text     <= SAY_BEAT;
          end else if (start_p) begin
            start_p  <= 1'b0;
            if (present) state <= S_BEGIN;            // a terminal that comes later gets a full picture anyway
          end
        end
      S_BEGIN: begin
        in_frame  <= 1'b1;
        opened    <= 1'b0;
        osc       <= 1'b0;
        cells     <= '0;
        run       <= '0;
        pos_ok    <= 1'b0;
        frame_no  <= frame_no + 1'b1;
        scrub     <= frame_no[3:0] == 4'd15;          // now and then a row and eight colours are sent
        deep      <= frame_no == 6'd63;               // again: transmission errors heal by themselves
        force_all <= force_p || direct != direct_q;
        force_p   <= 1'b0;
        direct_q  <= direct;
        if (direct || direct_q || frame_no[3:0] == 4'd15) begin
          f_ok <= 1'b0;
          b_ok <= 1'b0;
        end
        sty_new   <= sty_wr;
        narrow    <= cols <= 9'(COLS);
        ox        <= cols > 9'(COLS) ? (cols - 9'(COLS)) >> 1 : 9'd0;
        oy        <= rows > 8'(ROWS) ? (rows - 8'(ROWS)) >> 1 : 8'd0;
        last_c    <= cols >= 9'(COLS) ? 8'(COLS - 1) : cols[7:0] - 8'd1;
        last_r    <= rows >= 8'(ROWS) ? 6'(ROWS - 1) : rows[5:0] - 6'd1;
        force_lt  <= 8'd0;
        force_ge  <= 8'(COLS);
        rows_lt   <= 6'd0;
        rows_ge   <= 6'(VROWS);
        pal_addr  <= '0;
        w         <= '0;
        state     <= S_PAL;
      end

      // --------------------------------------------------------------- palette
      S_PAL:
        if (w == 3'd2) begin
          w <= '0;
          if (want) begin
            pal_ack <= 1'b1;
            state   <= S_ACK;
          end else state <= S_PALNEXT;
        end
      S_ACK:                                          // the colour counts as sent from now on
        if (direct_q) state <= S_PALNEXT;
        else if (w[2] && ready) begin
          go    <= 1'b1;
          text  <= osc ? SAY_ITEM : SAY_PAL;
          arg_a <= {1'b0, pal_addr ^ 8'hC0};
          osc   <= 1'b1;
          if (osc) state <= S_PALNEXT;
        end else if (w[2]) w <= w;
      S_PALNEXT:
        if (ready) begin
          pal_addr <= pal_addr + 1'b1;
          w        <= '0;
          state    <= pal_addr == 8'hFF ? S_PALEND : S_PAL;
        end
      S_PALEND: begin
        go    <= osc;
        text  <= SAY_ST;
        c     <= '0;
        state <= direct_q ? S_STYLE : S_SCROLL;
      end
      S_STYLE: begin                                  // text whose colours have changed
        if (pair_new) sty_new[c[3:0]] <= 1'b1;
        c <= c + 1'b1;
        if (c == 8'd15) state <= S_SCROLL;
      end

      // ------------------------------------------------------------- scrolling
      S_SCROLL:
        if (ready) begin
          r     <= '0;
          i     <= '0;
          state <= S_ROW;
          if (!force_all && (scroll_dx != 9'sd0 || scroll_dy != 7'sd0)) begin
            go       <= 1'b1;                         // cells that move in must not bring a colour along
            text     <= SAY_BG0;
            b_ok     <= 1'b0;
            force_lt <= scroll_dx[8] ? nx : 8'd0;
            force_ge <= scroll_dx[8] ? 8'(COLS) : 8'(COLS) - nx;
            rows_lt  <= scroll_dy[6] ? ny : 6'd0;
            rows_ge  <= scroll_dy[6] ? 6'(VROWS) : 6'(VROWS) - ny;
            org_c    <= turn_c < 0 ? 8'(turn_c + 9'sd160) : turn_c > 9'sd159 ? 8'(turn_c - 9'sd160) : turn_c[7:0];
            org_r    <= turn_r < 0 ? 6'(turn_r + 8'sd48) : turn_r > 8'sd47 ? 6'(turn_r - 8'sd48) : turn_r[5:0];
            state    <= scroll_dx != 9'sd0 ? S_HOME : S_REGION;
          end
        end
      S_HOME:
        if (ready) begin
          go    <= 1'b1;
          text  <= SAY_CUP;
          arg_a <= 9'(oy) + 9'(i) + 9'd1;
          arg_b <= left_w ? ox + 9'd161 - 9'(nx) : ox + 9'd1;
          state <= S_MOVE;
        end
      S_MOVE:
        if (ready) begin
          go    <= 1'b1;
          text  <= left_w ? SAY_SHIFT : scroll_dx[8] ? SAY_ICH : SAY_DCH;
          arg_a <= {1'b0, nx};
          arg_b <= ox + 9'd1;
          i     <= i + 1'b1;
          if (i == last_r || i == 6'(VROWS - 1)) state <= scroll_dy != 7'sd0 ? S_REGION : S_ROW;
          else if (left_w) state <= S_HOME;
        end
      S_REGION:
        if (ready) begin
          go    <= 1'b1;
          text  <= SAY_REGION;
          arg_a <= 9'(oy) + 9'd1;
          arg_b <= 9'(oy) + 9'(VROWS);
          state <= S_ROLL;
        end
      S_ROLL:
        if (ready) begin
          go    <= 1'b1;
          text  <= scroll_dy[6] ? SAY_SD : SAY_SU;
          arg_a <= {3'b0, ny};
          state <= S_ROW;
        end

      // ------------------------------------------------------------- the rows
      S_ROW:
        if (ready) begin
          if (detach_p || resync_p || !present) begin
            force_p <= 1'b1;
            state   <= S_CLOSE;
          end else if (beat_p) begin
            beat_p <= 1'b0;
            go     <= 1'b1;
            text   <= SAY_BEAT;
          end else begin
            row_go <= 1'b1;
            state  <= S_BUILD;
          end
        end
      S_BUILD: begin
        c <= '0;
        if (!row_go && !row_busy) state <= row_any ? S_FIND : S_NEXTROW;
      end
      S_NEXTROW: begin
        r     <= r + 1'b1;
        state <= r == 6'(ROWS - 1) ? S_CLOSE : S_ROW;
      end

      // ------------------------------------------------------- cells of a row
      S_FIND: begin
        w <= '0;
        if (rd_send) begin
          cells <= cells + 1'b1;
          state <= S_READ;
        end else if (c == 8'(COLS - 1)) state <= S_ROWEND;
        else c <= c + 1'b1;
      end
      S_READ:
        case (w)
          3'd3: begin                                 // cell_q has arrived
            is_none  <= cell_q[17];                   // the right half of a wide glyph: nothing to print
            is_text  <= cell_q[16] && code != 12'h020;
            is_blank <= cell_q[16] ? code == 12'h020 : cell_q[15:8] == cell_q[7:0];
            wide     <= cwide;
            x        <= cell_q[16] ? sty_q[15:8] : cell_q[15:8];
            y        <= cell_q[16] ? sty_q[7:0] : cell_q[7:0];
          end
          3'd5: begin                                 // the code point as well
            nf    <= low ? y : x;
            nb    <= low || is_blank ? x : y;
            setf  <= !is_blank && !(low ? fy : fx);
            setb  <= is_blank ? !bx && !fx : !(low ? bx : by);
            cp    <= is_text ? (code < 12'd128 ? {4'b0, code} : cpt)
                   : is_blank ? (bx || !fx ? 16'h0020 : 16'h2588) : low ? 16'h2584 : 16'h2580;
            more_f <= 1'b0;
            state <= is_none ? S_STEP : S_JOIN;
          end
          default: ;
        endcase
      S_JOIN:
        if (adj && !setf && !setb && !wide && cp == last_cp) begin
          run   <= run + 1'b1;
          pos_c <= pos_c + 1'b1;
          state <= S_STEP;
        end else begin
          back  <= S_GO;
          state <= S_FLUSH;
        end
      S_FLUSH:                                        // print the repeats that were counted
        if (ready) begin
          if (run == 8'd0) state <= back;
          else begin
            go    <= 1'b1;
            text  <= use_rep ? SAY_REP : SAY_GLYPH;
            arg_a <= {1'b0, run};
            run   <= use_rep ? 8'd0 : run - 1'b1;
          end
        end
      S_GO:
        if (ready) begin
          go    <= !adj;
          state <= S_SGR;
          arg_a <= 9'(oy) + 9'(r) + 9'd1;
          arg_b <= ox + 9'(c) + 9'd1;
          text  <= SAY_CUP;
          if (pos_ok && pos_r == r && c > pos_c) begin
            text  <= SAY_CUF;
            arg_a <= {1'b0, c - pos_c};
          end else if (pos_ok && pos_r + 6'd1 == r && pos_c == c + 8'd1) text <= edge_c ? SAY_CUD : SAY_CUDB;
        end
      S_SGR:
        if (ready) begin
          state    <= S_GLYPH;
          pal_addr <= setf ? nf : nb;
          w        <= '0;
          arg_a    <= sgr(nf, 1'b0);
          arg_b    <= sgr(nb, 1'b1);
          text     <= say_t'(6'(SAY_FS) + (setf && setb ? {4'b0001, long_b, long_f} : setf ? {5'b0, long_f} : {5'b00001, long_b}));
          if (setf || setb) begin
            if (direct_q) state <= S_RGB;
            else begin
              go   <= 1'b1;
              f    <= setf ? nf : f;
              b    <= setb ? nb : b;
              f_ok <= f_ok || setf;
              b_ok <= b_ok || setb;
            end
          end
        end
      S_RGB:                                          // one colour at a time
        if (w == 3'd3) begin
          go    <= 1'b1;
          state <= S_SGR;
          if (setf) begin
            text   <= setb ? SAY_DFO : SAY_DF;
            setf   <= 1'b0;
            more_f <= 1'b1;
            f      <= nf;
            f_ok   <= 1'b1;
          end else begin
            text   <= more_f ? SAY_DB2 : SAY_DB;
            setb   <= 1'b0;
            b      <= nb;
            b_ok   <= 1'b1;
          end
        end
      S_GLYPH:
        if (ready) begin
          go      <= 1'b1;
          text    <= SAY_GLYPH;
          last_cp <= cp;
          pos_ok  <= 1'b1;
          pos_r   <= r;
          pos_c   <= c + (wide ? 8'd2 : 8'd1);
          state   <= S_STEP;
        end
      S_STEP: begin
        c     <= c + 1'b1;
        state <= c == 8'(COLS - 1) ? S_ROWEND : S_FIND;
      end
      S_ROWEND: begin
        back  <= S_NEXTROW;
        state <= S_FLUSH;
      end

      // ----------------------------------------------------------- end of frame
      S_CLOSE:
        if (ready) begin
          dirty_cells <= cells;
          go          <= opened;
          text        <= SAY_CLOSE;
          frame_done  <= opened;
          state       <= S_DONE;
          if (scrub) scrub_row <= scrub_row == 6'(ROWS - 1) ? 6'd0 : scrub_row + 1'b1;
        end
      default:                                        // S_DONE
        if (ready) begin
          in_frame <= 1'b0;
          state    <= S_IDLE;
        end
    endcase

    sty_wr <= (state == S_BEGIN ? 16'h0 : sty_wr) | (bus.we && hit_s && bus.wdata != sty_old ? 16'h1 << bus.addr[3:0] : 16'h0);
    if (start)             start_p  <= 1'b1;
    if (redraw)            force_p  <= 1'b1;
    if (resync && present) resync_p <= 1'b1;
    if (heartbeat)         beat_p   <= 1'b1;
    if (detach) begin
      detach_p <= 1'b1;
      resync_p <= 1'b0;
      beat_p   <= 1'b0;
    end
    if (rst) begin
      state      <= S_IDLE;
      go         <= 1'b0;
      in_frame   <= 1'b0;
      opened     <= 1'b0;
      start_p    <= 1'b0;
      detach_p   <= 1'b0;
      resync_p   <= 1'b0;
      beat_p     <= 1'b0;
      force_p    <= 1'b1;
      direct_q   <= 1'b0;
      f_ok       <= 1'b0;
      b_ok       <= 1'b0;
      frame_no   <= '0;
      scrub_row  <= '0;
      org_r      <= '0;
      org_c      <= '0;
      sty_wr     <= '0;
      frame_done <= 1'b0;
      dirty_cells <= '0;
    end
  end
endmodule
`default_nettype wire
