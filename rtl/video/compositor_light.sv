// Lighting pass: eight light units evaluate their falloff in parallel, one terminal cell (two pixels) per clock.
// Each unit follows r^2 - dx^2 - dy^2 along the row by adding differences, without multipliers.
// HARDWARE.md section 12, Lighting.
`default_nettype none
module compositor_light
  import clawd_pkg::*;
(
  input  logic               clk,
  input  logic               rst,
  input  logic               go,
  output logic               busy,
  input  logic signed [11:0] cam_x,
  input  logic signed [11:0] cam_y,
  input  mapdesc_t           mt,
  input  logic [5:0]         ambient,
  input  logic [63:0]        unlit,     // colours that are always fully lit
  input  logic [15:0]        tick_cnt,
  output logic [4:0]         reg_a,     // light registers {light, word}, combinational
  input  logic [15:0]        reg_q,
  output logic [12:0]        rd_a,      // back buffer, data 2 clocks later
  input  logic [15:0]        rd_q,
  output logic               we,
  output logic [12:0]        wr_a,
  output logic [15:0]        wr_d
);
  localparam int VB = 21;                   // enough for a light that still touches the view

  typedef enum logic [3:0] {S_IDLE, S_X, S_Y, S_CTL, S_NEAR, S_SIZE, S_SQR, S_SQX, S_SQY, S_SUM, S_SAVE, S_LOAD, S_RUN, S_DRAIN} state_t;
  state_t             state;
  logic [2:0]         i;
  logic [7:0]         col;
  logic [5:0]         row;
  logic [2:0]         drain;

  // ------------------------------------------------------------ setup of one light
  logic signed [12:0] lx, ly;               // centre on the screen
  logic signed [12:0] turned;
  logic [15:0]        ctl;
  logic [15:0]        flame;                // flicker noise
  logic [7:0]         dim, rad;
  logic signed [12:0] m_a;
  logic signed [25:0] m_p;
  logic signed [VB-1:0] acc;
  logic               off;                  // disabled or too far away
  assign flame  = hash8x({3'b0, tick_cnt[15:3]}, {13'b0, i});
  assign dim    = flame[7:0] & ~(8'hFF << ctl[14:12]);
  assign turned = $signed({2'b0, 11'(lx + 13'sd176) & ({mt.w, 3'b000} - 11'd1)}) - 13'sd176;
  assign reg_a  = {i, state == S_X ? 2'd0 : state == S_Y ? 2'd1 : 2'd2};

  // value at the left edge of the current row, and how much the next row adds
  logic signed [VB-1:0] edge_q, edge_d;
  logic signed [15:0]   slope_q, slope_d;
  logic signed [11:0]   dx_q;               // 2 lx - 1
  logic [3:0]           sh_q;
  logic                 save;
  assign save    = state == S_SAVE || state == S_LOAD;
  assign edge_d  = state == S_SAVE ? (off ? -21'sd1 : acc) : slope_q == 16'sh7FFF ? edge_q : edge_q + VB'(slope_q);
  assign slope_d = state == S_SAVE ? (off ? 16'sh7FFF : 16'(ly * 4) - 16'sd4) : slope_q == 16'sh7FFF ? slope_q : slope_q - 16'sd8;
  lutram #(.W(VB), .D(8)) u_edge  (.clk, .we(save), .waddr(i), .wdata(edge_d), .raddr(i), .rdata(edge_q));
  lutram #(.W(16), .D(8)) u_slope (.clk, .we(save), .waddr(i), .wdata(slope_d), .raddr(i), .rdata(slope_q));
  lutram #(.W(16), .D(8)) u_step  (.clk, .we(state == S_SAVE), .waddr(i), .wdata({off ? 12'sd0 : 12'(lx * 2) - 12'sd1, ctl[11:8]}), .raddr(i), .rdata({dx_q, sh_q}));

  // ------------------------------------------------------------- eight light units
  logic [5:0]           glow [0:7];
  logic                 load, run;
  assign load = state == S_LOAD;
  assign run  = state == S_RUN;
  generate
    for (genvar g = 0; g < 8; g++) begin : g_light
      logic signed [VB-1:0] v;              // r^2 - dx^2 - dy^2 at the current cell
      logic signed [11:0]   d;              // what the next column adds
      logic [3:0]           sh;
      logic [VB-1:0]        s;
      logic                 dark;
      assign s = v >> sh;
      always_ff @(posedge clk) begin
        if (load && i == 3'(g)) begin
          v    <= edge_q;
          d    <= dx_q;
          sh   <= sh_q;
          dark <= slope_q == 16'sh7FFF;
        end else if (run) begin
          v <= v + VB'(d);
          d <= d - 12'sd2;
        end
        glow[g] <= (dark || v[VB-1]) ? 6'd0 : |s[VB-1:6] ? 6'd63 : s[5:0];
      end
    end
  endgenerate

  // --------------------------------------------- sum, dither, level, one cell per clock
  logic [7:0]  s0, s1, s1d;
  logic [8:0]  s2;
  logic [9:0]  s3;
  logic [5:0]  total;
  logic [15:0] q3, q4;                      // pixels of the cell, waiting for the sum
  logic [4:0]  live;
  logic [12:0] at [0:4];
  logic [1:0]  bx [0:3];
  logic        by;
  logic [5:0]  c_hi, c_lo;
  assign c_hi = q4[13:8];
  assign c_lo = q4[5:0];
  function automatic logic [1:0] level(input logic [5:0] light, input logic [3:0] dither, input logic lit);
    logic [2:0] n;
    n     = 3'((7'(light) + 7'(dither)) >> 4);
    level = (lit || n[2]) ? 2'd3 : n[1:0];
  endfunction
  assign by   = row[0] ^ cam_y[1];
  assign rd_a = at[0];
  assign s3   = {1'b0, s2} + {2'b0, s1d};

  always_ff @(posedge clk) begin
    m_p <= m_a * m_a;
    case (state)
      S_IDLE: begin
        i     <= '0;
        row   <= '0;
        at[0] <= '0;
        if (go) state <= S_X;
      end
      S_X: begin
        lx    <= 13'($signed(reg_q[11:0])) - 13'(cam_x);
        state <= S_Y;
      end
      S_Y: begin
        ly    <= 13'($signed(reg_q[11:0])) - 13'(cam_y);
        if (mt.wrap) lx <= turned;
        state <= S_CTL;
      end
      S_CTL: begin
        ctl   <= reg_q;
        state <= S_NEAR;
      end
      S_NEAR: begin
        rad   <= ctl[7:0] > dim ? ctl[7:0] - dim : 8'd0;
        off   <= !ctl[15] || lx < -13'sd256 || lx > 13'sd415 || ly < -13'sd256 || ly > 13'sd351;
        state <= S_SIZE;
      end
      S_SIZE: begin
        m_a   <= $signed({5'b0, rad});
        state <= S_SQR;
      end
      S_SQR: begin
        m_a   <= lx;
        state <= S_SQX;
      end
      S_SQX: begin
        acc   <= m_p[VB-1:0];
        m_a   <= ly;
        state <= S_SQY;
      end
      S_SQY: begin
        acc   <= acc - m_p[VB-1:0];
        state <= S_SUM;
      end
      S_SUM: begin
        acc   <= acc - m_p[VB-1:0];
        state <= S_SAVE;
      end
      S_SAVE: begin
        i     <= i + 1'b1;
        state <= S_X;
        if (i == 3'd7) state <= S_LOAD;
      end

      // ---- a row: load the units one after the other, then all of them run
      S_LOAD: begin
        i   <= i + 1'b1;
        col <= '0;
        if (i == 3'd7) state <= S_RUN;
      end
      S_RUN: begin
        at[0] <= at[0] + 1'b1;
        col   <= col + 1'b1;
        drain <= '1;
        if (col == 8'd159) state <= S_DRAIN;
      end
      S_DRAIN: begin
        drain <= drain - 1'b1;
        if (drain == 3'd2) begin
          row   <= row + 1'b1;
          state <= S_LOAD;
          if (row == 6'd47) state <= S_IDLE;
        end
      end
      default: state <= S_IDLE;
    endcase

    live <= {live[3:0], run};
    for (int n = 1; n < 5; n++) at[n] <= at[n-1];
    bx[0] <= col[1:0] + cam_x[1:0];
    for (int n = 1; n < 4; n++) bx[n] <= bx[n-1];
    s0    <= 8'(glow[0]) + 8'(glow[1]) + 8'(glow[2]) + 8'(glow[3]);
    s1    <= 8'(glow[4]) + 8'(glow[5]) + 8'(glow[6]) + 8'(glow[7]);
    s2    <= {1'b0, s0} + {3'b0, ambient};
    s1d   <= s1;
    total <= s3 > 10'd63 ? 6'd63 : s3[5:0];
    q3    <= rd_q;
    q4    <= q3;
    we    <= live[3];
    wr_a  <= at[4];
    wr_d  <= {level(total, bayer(bx[3], {by, 1'b0}), unlit[c_hi]), c_hi, level(total, bayer(bx[3], {by, 1'b1}), unlit[c_lo]), c_lo};
    if (rst) begin
      state <= S_IDLE;
      live  <= '0;
      we    <= 1'b0;
    end
  end
  assign busy = state != S_IDLE || |live || we;
  wire unused_l = &{1'b0, reg_q[15:12], flame[15:8], tick_cnt[2:0], q4[15:14], q4[7:6], m_p[25:VB], mt.base, mt.h, cam_y[0]};
endmodule
`default_nettype wire
