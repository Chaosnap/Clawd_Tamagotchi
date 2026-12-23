// Backdrop generator: flat colour, sky with two rows of hills, wallpaper, cave rock or circuit board.
// Works column by column, two clocks per pixel. HARDWARE.md section 12, Backdrop.
`default_nettype none
module compositor_back
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic               clk,
  input  logic               rst,
  input  logic               go,
  input  logic               land,     // only the hills and the ground of a SKY backdrop
  output logic               busy,
  input  logic [2:0]         mode,
  input  logic [15:0]        bga,
  input  logic [15:0]        bgb,
  input  logic [15:0]        bgc,
  input  logic [7:0]         stars,
  input  logic signed [11:0] cam_x,
  input  logic signed [11:0] cam_y,
  output logic [7:0]         hill_a,   // HILLS index, data 2 clocks later
  input  logic [15:0]        hill_q,
  output pix_t               pix
);
  // ------------------------------------------------------------ columns and rows
  typedef enum logic [1:0] {S_IDLE, S_SETUP, S_RUN, S_DRAIN} state_t;
  state_t             state;
  logic [2:0]         k;
  logic [7:0]         x;
  logic [6:0]         y;
  logic               ph;              // two clocks per pixel: coarse and fine texture
  logic signed [12:0] sum, shifted;
  logic signed [12:0] wx, cx;          // world column, and the one the texture uses
  logic [7:0]         near, far, starx;
  logic signed [11:0] slow_y;          // camera row for the texture
  always_comb
    case (k)
      3'd0:    shifted = 13'(cam_x >>> 1);
      3'd1:    shifted = 13'(cam_x >>> 2);
      3'd2:    shifted = 13'(cam_x >>> 3);
      default: shifted = 13'(cam_x);
    endcase

  always_ff @(posedge clk) begin
    case (state)
      S_IDLE: begin
        x <= '0;
        k <= '0;
        if (go) state <= S_SETUP;
      end
      S_SETUP: begin
        k   <= k + 1'b1;
        y   <= '0;
        ph  <= 1'b0;
        sum <= $signed({5'b0, x}) + shifted;
        case (k)
          3'd1: begin
            hill_a <= sum[8:1];
            cx     <= sum;
          end
          3'd2: hill_a <= sum[8:1];
          3'd3: starx  <= sum[7:0];
          3'd4: begin
            near <= hill_q[15:8];
            wx   <= sum;
            if (!bgc[15]) cx <= sum;
          end
          3'd5: far <= hill_q[7:0];
          3'd6: state <= S_RUN;
          default: ;
        endcase
      end
      S_RUN: begin
        k  <= '0;
        ph <= !ph;
        if (ph) begin
          y <= y + 1'b1;
          if (y == 7'd95) state <= S_DRAIN;
        end
      end
      S_DRAIN: begin                       // the pipeline still uses the values of this column
        k <= k + 1'b1;
        if (k == 3'd6) begin
          k <= '0;
          x <= x + 1'b1;
          if (x == 8'd159) state <= S_IDLE;
          else state <= S_SETUP;
        end
      end
      default: state <= S_IDLE;
    endcase
    if (rst) state <= S_IDLE;
  end
  assign busy = state != S_IDLE;

  // --------------------------------------------------------------------- pixels
  logic               a_v, b_v, c_v, d_v, a_ph, b_ph, c_ph, d_ph;
  logic [6:0]         a_y, b_y, c_y, d_y;
  logic signed [12:0] a_wy, a_cy, b_wy, c_wy, d_wy;
  logic [3:0]         b_cy, c_cy, d_cy;    // place inside a circuit tile
  logic [15:0]        hx, hy, b_a, c_b, c_c, d_h;
  logic signed [12:0] b_d, c_d, d_d;       // height above the horizon
  logic [8:0]         b_m;
  logic [16:0]        c_p, d_p;
  logic               coarse;
  always_comb begin
    hx = 16'(cx);
    hy = 16'(a_cy);
    case (mode)
      3'(BG_SKY): begin
        hx = {8'b0, starx};
        hy = 16'(a_wy);
      end
      3'(BG_CAVE):
        if (!a_ph) begin
          hx = 16'(cx >>> 3);
          hy = 16'(a_cy >>> 2);
        end
      default: begin                       // circuit
        hx = 16'(cx >>> 4);
        hy = 16'(a_cy >>> 4);
      end
    endcase
  end
  // clawd_pkg::hash8x in three steps
  assign c_c = c_b ^ (c_b >> 5);

  logic [2:0]  band;
  logic [13:0] lift;
  logic [15:0] cell_w;
  logic [9:0]  tile;
  logic        trace, bar, post;
  logic [5:0]  col;
  logic        show;
  logic [1:0]  step;
  always_comb begin
    lift   = {1'b0, d_p[16:4]} + {10'b0, bayer(wx[1:0], d_wy[1:0])};
    band   = lift[13:4] > 10'd4 ? 3'd4 : lift[6:4];
    cell_w = d_wy < $signed({5'b0, bgc[7:0]}) ? bga : bgb;
    tile   = cell_w[9:0] + {8'b0, d_wy[3], wx[3]};
    bar    = d_cy == 4'd8;
    post   = cx[3:0] == 4'd8;
    step   = 2'((5'(cx[3:0]) + 5'(d_cy)) >> 2);
    case (d_h[1:0])
      2'd0:    trace = bar;
      2'd1:    trace = post;
      2'd2:    trace = (bar && cx[3:0] <= 4'd8) || (post && d_cy >= 4'd8);
      default: trace = bar || (cx[3:0] >= 4'd6 && cx[3:0] <= 4'd10 && d_cy >= 4'd6 && d_cy <= 4'd10);
    endcase
    col  = bga[5:0];
    show = !land;
    case (mode)
      3'(BG_SKY): begin
        col = C_SKY4 - {3'b0, band};
        if (d_h[15:8] == 8'd0 && d_h[7:0] < stars && band != 3'd0) col = C_STAR;
        if (d_d <= $signed({5'b0, far})) begin
          col  = (bgc[15] && d_d == $signed({5'b0, far})) ? bgc[11:6] : C_HILLF;
          show = 1'b1;
        end
        if (d_d <= $signed({5'b0, near})) begin
          col  = (bgc[15] && d_d == $signed({5'b0, near})) ? bgc[5:0] : C_HILLN;
          show = 1'b1;
        end
        if (d_d <= 13'sd0) begin
          col  = C_HILLN;
          show = 1'b1;
        end
      end
      3'(BG_CAVE): begin
        if (d_h[7:0] < bgb[7:0]) col = bga[11:6];
        if (coarse) col = bgc[5:0];
      end
      3'(BG_CIRCUIT):
        if (trace) col = d_h[2] ? bgb[5:0] + {4'b0, step} : bga[11:6];
      default: ;
    endcase
  end

  assign slow_y = bgc[15] ? cam_y >>> 1 : cam_y;
  always_ff @(posedge clk) begin
    // counters -> A: world row
    a_v  <= state == S_RUN;
    a_ph <= ph;
    a_y  <= y;
    a_wy <= $signed({6'b0, y}) + 13'(cam_y);
    a_cy <= $signed({6'b0, y}) + 13'(slow_y);
    // A -> B: hash input, height
    b_v  <= a_v;
    b_ph <= a_ph;
    b_y  <= a_y;
    b_wy <= a_wy;
    b_cy <= a_cy[3:0];
    b_a  <= hx ^ {hy[8:0], hy[15:9]};
    b_d  <= $signed({5'b0, bga[7:0]}) - a_wy;
    // B -> C
    c_v  <= b_v;
    c_ph <= b_ph;
    c_y  <= b_y;
    c_wy <= b_wy;
    c_cy <= b_cy;
    c_b  <= b_a + {b_a[12:0], 3'b000};
    c_d  <= b_d;
    c_p  <= b_m * bgb[7:0];
    // C -> D
    d_v  <= c_v;
    d_ph <= c_ph;
    d_y  <= c_y;
    d_wy <= c_wy;
    d_cy <= c_cy;
    d_h  <= (c_c + {c_c[11:0], 4'b0000}) ^ ((c_c + {c_c[11:0], 4'b0000}) >> 7);
    d_d  <= c_d;
    d_p  <= c_p;
    // D -> out, on the second clock of every pixel
    coarse <= d_h[7:0] < bgb[15:8];
    pix    <= {d_v && d_ph && show, mode == 3'(BG_PATTERN), 1'b1, 1'b0, 1'b0, tile, d_wy[2:0], wx[2:0], 1'b0, cell_w[13:10],
               {4'b0, x}, {5'b0, d_y}, col};
    if (rst) begin
      {a_v, b_v, c_v, d_v} <= '0;
      pix.valid <= 1'b0;
    end
  end
  assign b_m = b_d < 13'sd0 ? 9'd0 : b_d > 13'sd511 ? 9'd511 : b_d[8:0];
  wire unused_b = &{1'b0, d_p[3:0], lift[3:0], cell_w[15:14], bgc[14:12], wx[12:4]};
endmodule
`default_nettype wire
