// Blitter: turns one tile, sprite or rectangle into a stream of pixels. Sprites can be mirrored, doubled and
// posed (stretch, sway, tilt); tools/pixart.py: posed() is the reference. HARDWARE.md section 12.
`default_nettype none
module compositor_blit
  import clawd_pkg::*;
(
  input  logic  clk,
  input  logic  rst,
  input  logic  go,
  output logic  busy,      // from the clock after `go` until the last pixel is at `pix`
  input  blit_t b,
  output pix_t  pix
);
  typedef enum logic [2:0] {B_IDLE, B_LINE, B_MUL, B_ROW, B_PIX, B_NEXT} state_t;
  state_t             state;
  logic signed [3:0]  t, s;
  logic signed [2:0]  k;
  logic [4:0]         q;
  logic signed [9:0]  total;               // rows drawn
  logic signed [9:0]  line;                // row being drawn, 0 = top
  logic signed [9:0]  src, lk;             // source row
  logic [3:0]         ex, tabs;            // copies of the first leg row above its place, |tilt|
  logic               skip, upper;
  logic [10:0]        m_row;
  logic signed [13:0] m_sway;
  logic signed [6:0]  m_tilt;
  logic signed [9:0]  above;               // rows below the one being drawn
  logic [13:0]        row;
  logic signed [9:0]  sway, rel;
  logic signed [9:0]  tacc, tstart;
  logic signed [3:0]  tstep;
  logic [7:0]         c, w;
  logic               subx, suby;
  assign {q, k, s, t} = b.rect ? 16'd0 : b.pose;
  assign w     = b.rect ? b.rw : {2'b0, b.ww, 3'b0};
  assign tabs  = t[3] ? 4'(-t) : 4'(t);
  assign lk    = line - 10'(k);
  assign above = total - 10'sd1 - line + $signed({6'b0, ex});

  // three stages between the counters and the output
  logic               va, vb;
  logic signed [9:0]  a_x, a_y, b_x, b_y;
  logic [1:0]         a_sub, b_sub;
  logic [13:0]        a_row, b_row;
  logic [2:0]         a_nib, b_nib;
  logic signed [11:0] cx, cy;
  assign cx   = b.left + (b.x2 ? {b_x[9], b_x, b_sub[0]} : 12'(b_x));
  assign cy   = b.feet + (b.x2 ? {b_y[9], b_y, b_sub[1]} : 12'(b_y));
  assign busy = state != B_IDLE || va || vb;

  always_ff @(posedge clk) begin
    va     <= 1'b0;
    vb     <= va;
    m_row  <= src[7:0] * b.ww;
    m_sway <= s * above;
    m_tilt <= t * $signed({1'b0, b.ww});
    case (state)
      B_IDLE: begin
        ex   <= '0;
        c    <= '0;
        subx <= 1'b0;
        suby <= 1'b0;
        if (go) state <= B_NEXT;
        total <= $signed({2'b0, b.h}) + 10'(k);
        line  <= $signed({2'b0, b.h}) + 10'(k);
      end
      B_NEXT: begin                        // the next row up, or one more copy of this one
        state <= B_LINE;
        if (t != 4'sd0 && src == $signed({5'b0, q}) + 10'sd1 && !skip && line != total && ex != tabs) begin
          ex    <= ex + 1'b1;
          state <= B_MUL;
        end else begin
          ex   <= '0;
          line <= line - 10'sd1;
          if (line <= 10'sd0 || w == 8'd0 || b.h == 8'd0) state <= B_IDLE;
        end
      end
      B_LINE: begin                        // which source row belongs here
        if (!k[2]) src <= line <= $signed({5'b0, q}) ? line : lk < $signed({5'b0, q}) ? $signed({5'b0, q}) : lk;
        else       src <= line < $signed({5'b0, q}) + 10'sd1 + 10'(k) ? line : lk;
        state <= B_MUL;
      end
      B_MUL: begin                         // the products are formed here
        skip  <= src >= $signed({2'b0, b.h});
        upper <= src <= $signed({5'b0, q});
        state <= B_ROW;
      end
      B_ROW: begin
        row    <= b.base + {3'b0, m_row};
        sway   <= 10'(m_sway >>> 4);
        rel    <= -above - 10'sd1;
        tacc   <= upper ? -$signed({m_tilt[6], m_tilt, 2'b00}) : 10'sd0;
        tstart <= upper ? -$signed({m_tilt[6], m_tilt, 2'b00}) : 10'sd0;
        tstep  <= upper ? t : 4'sd0;
        if (skip) state <= B_NEXT;
        else state <= B_PIX;
      end
      B_PIX: begin
        va    <= 1'b1;
        a_x   <= $signed({2'b0, c}) + sway;
        a_y   <= rel + (tacc >>> 4);
        a_sub <= {suby, subx};
        a_row <= row + {9'b0, c[7:3]};
        a_nib <= c[2:0];
        subx  <= b.x2 && !subx;
        if (!b.x2 || subx) begin
          c    <= c + 1'b1;
          tacc <= tacc + 10'(tstep);
          if (c == w - 8'd1) begin
            c    <= '0;
            tacc <= tstart;
            suby <= b.x2 && !suby;
            if (!b.x2 || suby) state <= B_NEXT;
          end
        end
      end
      default: state <= B_IDLE;
    endcase
    // mirror, double, place
    b_x   <= b.flipx ? $signed({2'b0, w}) - 10'sd1 - a_x : a_x;
    b_y   <= b.flipy ? -10'sd1 - a_y - total : a_y;
    b_sub <= a_sub;
    b_row <= a_row;
    b_nib <= a_nib;
    pix   <= {vb && !(b.ghost && (cx[0] ^ cy[0] ^ b.gpar)), !b.rect, 1'b0, b.white, b_row, b_nib, b.pal, cx, cy, b.color};
    if (rst) begin
      state     <= B_IDLE;
      skip      <= 1'b0;
      va        <= 1'b0;
      vb        <= 1'b0;
      pix.valid <= 1'b0;
    end
  end
  wire unused_b = &{1'b0, src[9:8], m_sway[3:0]};
endmodule
`default_nettype wire
