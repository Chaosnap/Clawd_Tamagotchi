// Turns 64 base colours into the 256 colours {level, colour} that the terminal shows.
// HARDWARE.md section 13; tb/ref/palette.py is the reference model.
//
// One multiplier, 24 clocks per colour: light level, luma, saturation or theme, fade and flash.
// CUR holds the colours just computed, SENT what the terminal has been told.
`default_nettype none
module palette_engine
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        start,
  output logic        busy,
  input  logic [7:0]  pal_addr,
  output logic [23:0] pal_rgb,       // {r,g,b} as sent, 2 clocks after pal_addr
  output logic        pal_dirty,     // differs visibly from the current colour, 2 clocks after pal_addr
  output logic        pal_diff,      // differs at all
  input  logic        pal_ack        // the current colour of pal_addr is going to be sent: SENT <= CUR
);
  // ------------------------------------------------------------------ registers
  logic        hit_p, hit_b, wr;
  logic [7:0]  fade, flash, sat;
  logic [1:0]  theme;
  logic [63:0] unlit;
  logic [15:0] c_sel [0:3];
  logic [7:0]  c_per [0:3];
  logic [2:0]  phase [0:3];
  logic [7:0]  timer [0:3];
  assign hit_p = bus.addr[15:6] == B_PAL[15:6] && !bus.addr[5];      // 0x1500..0x151F
  assign hit_b = bus.addr[15:7] == B_PALBASE[15:7];
  assign wr    = bus.we && (hit_p || hit_b);

  // light level transforms and base colours: one copy for the engine, one for the bus
  logic [3:0]  lv_a;
  logic [15:0] lv_q, lv_r;
  logic [5:0]  ba;
  logic [15:0] rg_q, rg_r;
  logic [7:0]  bl_q, bl_r;
  logic        lv_we;
  logic [6:0]  ra1;
  assign lv_we = bus.we && hit_p && !bus.addr[4];
  lutram #(.W(16), .D(16)) u_lv  (.clk, .we(lv_we), .waddr(bus.addr[3:0]), .wdata(bus.wdata), .raddr(lv_a), .rdata(lv_q));
  lutram #(.W(16), .D(16)) u_lvr (.clk, .we(lv_we), .waddr(bus.addr[3:0]), .wdata(bus.wdata), .raddr(ra1[3:0]), .rdata(lv_r));
  lutram #(.W(16), .D(64), .INIT("pal_rg.mem")) u_rg  (.clk, .we(bus.we && hit_b && !bus.addr[0]), .waddr(bus.addr[6:1]), .wdata(bus.wdata), .raddr(ba), .rdata(rg_q));
  lutram #(.W(16), .D(64), .INIT("pal_rg.mem")) u_rgr (.clk, .we(bus.we && hit_b && !bus.addr[0]), .waddr(bus.addr[6:1]), .wdata(bus.wdata), .raddr(ra1[6:1]), .rdata(rg_r));
  lutram #(.W(8),  .D(64), .INIT("pal_b.mem"))  u_bl  (.clk, .we(bus.we && hit_b && bus.addr[0]), .waddr(bus.addr[6:1]), .wdata(bus.wdata[7:0]), .raddr(ba), .rdata(bl_q));
  lutram #(.W(8),  .D(64), .INIT("pal_b.mem"))  u_blr (.clk, .we(bus.we && hit_b && bus.addr[0]), .waddr(bus.addr[6:1]), .wdata(bus.wdata[7:0]), .raddr(ra1[6:1]), .rdata(bl_r));

  logic        rp1, rb1, r2;
  logic [15:0] rq;
  always_ff @(posedge clk) begin
    rp1 <= bus.re && hit_p && !rst;
    rb1 <= bus.re && hit_b && !rst;
    ra1 <= bus.addr[6:0];
    r2  <= rp1 || rb1;
    rq  <= '0;
    if (rb1) rq <= ra1[0] ? {8'b0, bl_r} : rg_r;
    else if (!ra1[4]) rq <= lv_r;
    else
      case (ra1[3:0])
        4'h0: rq <= {8'b0, fade};
        4'h1: rq <= {8'b0, flash};
        4'h2: rq <= {14'b0, theme};
        4'h3: rq <= {8'b0, sat};
        4'h4, 4'h5, 4'h6, 4'h7: rq <= unlit[{ra1[1:0], 4'b0} +: 16];
        default: rq <= ra1[0] ? {8'b0, c_per[ra1[2:1]]} : c_sel[ra1[2:1]];
      endcase
    rdata <= r2 ? rq : 16'h0;
  end

  // ------------------------------------------------------------- the calculation
  // Phase 0 finds the base colour. Phases 1 to 4 (level, luma, saturation or theme, fade) take five
  // steps each: channel o starts its product in step o = 0..2 and uses the result in step o + 2.
  logic               again, advance;
  logic [7:0]         idx;                   // {level, colour}
  logic [2:0]         ph, o;
  logic signed [9:0]  ma, mb;
  logic signed [18:0] mp;
  logic [1:0]         sc, rc;                // channel started, channel finished in this step
  logic [7:0]         ch [0:2];
  logic [7:0]         y;
  logic [15:0]        acc, sum;
  logic               lit, cur_we;
  logic [2:0]         rel [0:3];
  logic [3:0]         match;
  logic [5:0]         from;
  logic [3:0]         pos, wrapped;
  logic [2:0]         len1;
  logic [7:0]         lv_b;
  logic [8:0]         k_th;                  // theme factor and offset
  logic [7:0]         a_th;
  assign sc      = o[1:0];
  assign rc      = o[1:0] - 2'd2;
  assign wrapped = pos > {1'b0, len1} ? pos - {1'b0, len1} - 4'd1 : pos;
  assign sum     = acc + mp[15:0];

  always_comb begin
    case ({theme, sc})
      {2'd1, 2'd0}: k_th = 9'd141;
      {2'd1, 2'd1}: k_th = 9'd189;
      {2'd1, 2'd2}: k_th = 9'd77;
      {2'd2, 2'd1}: k_th = 9'd169;
      {2'd2, 2'd2}: k_th = 9'd46;
      {2'd3, 2'd0}: k_th = 9'd220;
      {2'd3, 2'd1}: k_th = 9'd236;
      default:      k_th = 9'd256;
    endcase
    a_th = theme != 2'd1 ? 8'd0 : rc == 2'd0 ? 8'd16 : rc == 2'd1 ? 8'd28 : 8'd12;
    lv_a = {idx[7:6], 2'd0};                 // mul_rg, mul_b, add_rg, add_b
    if (ph == 3'd0) lv_a[1:0] = 2'd1;
    else if (o == 3'd4) lv_a[1:0] = 2'd3;
    else if (o[1]) lv_a[1:0] = 2'd2;
  end

  function automatic logic [7:0] sat_add(input logic [8:0] p, input logic [7:0] add);
    logic [9:0] s;
    s = {1'b0, p} + {2'b0, add};
    sat_add = s > 10'd255 ? 8'd255 : s[7:0];
  endfunction
  function automatic logic [7:0] grey(input logic signed [11:0] p, input logic [7:0] y0);
    logic signed [11:0] s;
    s = p + $signed({4'b0, y0});
    grey = s < 12'sd0 ? 8'd0 : s > 12'sd255 ? 8'd255 : s[7:0];
  endfunction

  always_ff @(posedge clk) begin
    cur_we <= 1'b0;
    mp     <= 19'(ma * mb);
    if (wr || (start && busy)) again <= 1'b1;
    if (!busy) begin
      ph  <= '0;
      o   <= '0;
      idx <= '0;
      if (again || start) begin
        busy  <= 1'b1;
        again <= wr;
      end
    end else begin
      o <= o + 1'b1;
      if (ph == 3'd0 ? o == 3'd2 : o == 3'd4) begin
        ph <= ph + 1'b1;
        o  <= '0;
      end
      case (ph)
        3'd0:
          case (o)
            3'd0: begin                      // which colour cycle, if any
              for (int i = 0; i < 4; i++) begin
                rel[i]   <= 3'(idx[5:0] - c_sel[i][5:0]);
                match[i] <= c_sel[i][15] && idx[5:0] >= c_sel[i][5:0] && idx[5:0] - c_sel[i][5:0] <= {3'b0, c_sel[i][10:8]};
              end
              lit  <= !unlit[idx[5:0]];
              lv_b <= lv_q[7:0];
            end
            3'd1: begin
              from <= idx[5:0];
              pos  <= '0;
              len1 <= '0;
              for (int i = 3; i >= 0; i--)
                if (match[i]) begin
                  from <= c_sel[i][5:0];
                  pos  <= {1'b0, rel[i]} + {1'b0, phase[i]};
                  len1 <= c_sel[i][10:8];
                end
            end
            default: ba <= from + {2'b0, wrapped};
          endcase
        3'd1: begin                          // light level
          if (o == 3'd0) {ch[0], ch[1], ch[2]} <= {rg_q, bl_q};
          case (o)
            3'd0: {ma, mb} <= {2'b0, rg_q[15:8], 2'b0, lv_q[15:8]};
            3'd1: {ma, mb} <= {2'b0, ch[1], 2'b0, lv_q[7:0]};
            default: {ma, mb} <= {2'b0, ch[2], 2'b0, lv_b};
          endcase
          if (o >= 3'd2 && lit) ch[rc] <= sat_add(mp[15:7], rc == 2'd0 ? lv_q[15:8] : lv_q[7:0]);
        end
        3'd2: begin                          // luma
          ma <= $signed({2'b0, ch[sc]});
          mb <= sc == 2'd0 ? 10'sd77 : sc == 2'd1 ? 10'sd151 : 10'sd28;
          acc <= o == 3'd2 ? mp[15:0] : sum;
          y   <= sum[15:8];
        end
        3'd3: begin                          // saturation, or grey tinted by the theme
          ma <= theme == 2'd0 ? $signed({2'b0, ch[sc]}) - $signed({2'b0, y}) : $signed({2'b0, y});
          mb <= theme == 2'd0 ? $signed({2'b0, sat}) : $signed({1'b0, k_th});
          if (o >= 3'd2) ch[rc] <= theme == 2'd0 ? grey(mp[18:7], y) : mp[15:8] + a_th;
        end
        3'd4: begin                          // fade and flash
          ma <= $signed({2'b0, ch[sc]});
          mb <= $signed({2'b0, fade});
          if (o >= 3'd2) ch[rc] <= sat_add(mp[15:7], flash);
          cur_we <= o == 3'd4;
        end
        default: begin                       // CUR is being written
          ph  <= '0;
          o   <= '0;
          idx <= idx + 1'b1;
          if (idx == 8'hFF) busy <= 1'b0;
        end
      endcase
    end

    // the colour cycles take a step on `start`, between two colours
    if (start) advance <= 1'b1;
    if ((start || advance) && (!busy || ph == 3'd5)) begin
      advance <= 1'b0;
      for (int i = 0; i < 4; i++) begin
        if ({1'b0, timer[i]} + 9'd1 >= {1'b0, c_per[i]}) begin
          timer[i] <= '0;
          if (c_sel[i][14]) phase[i] <= phase[i] == 3'd0 ? c_sel[i][10:8] : phase[i] - 1'b1;
          else              phase[i] <= phase[i] >= c_sel[i][10:8] ? 3'd0 : phase[i] + 1'b1;
        end else timer[i] <= timer[i] + 1'b1;
      end
    end

    if (bus.we && hit_p && bus.addr[4])
      case (bus.addr[3:0])
        4'h0: fade  <= |bus.wdata[15:8] ? 8'd255 : bus.wdata[7:0];
        4'h1: flash <= |bus.wdata[15:8] ? 8'd255 : bus.wdata[7:0];
        4'h2: theme <= bus.wdata[1:0];
        4'h3: sat   <= |bus.wdata[15:8] ? 8'd255 : bus.wdata[7:0];
        4'h4, 4'h5, 4'h6, 4'h7: unlit[{bus.addr[1:0], 4'b0} +: 16] <= bus.wdata;
        default:
          if (bus.addr[0]) c_per[bus.addr[2:1]] <= |bus.wdata[15:8] ? 8'd255 : bus.wdata[7:0];
          else begin
            c_sel[bus.addr[2:1]] <= bus.wdata;
            phase[bus.addr[2:1]] <= '0;
            timer[bus.addr[2:1]] <= '0;
          end
      endcase
    if (rst) begin
      busy    <= 1'b0;
      again   <= 1'b1;                       // show something after a reset
      advance <= 1'b0;
      cur_we  <= 1'b0;
      fade    <= 8'd128;
      flash   <= 8'd0;
      theme   <= 2'd0;
      sat     <= 8'd128;
      unlit   <= {16'hF0FF, 16'h8000, 32'h0};
      for (int i = 0; i < 4; i++) begin
        c_sel[i] <= '0;
        c_per[i] <= '0;
        phase[i] <= '0;
        timer[i] <= '0;
      end
    end
  end

  // ------------------------------------------------- CUR, SENT and the terminal
  logic [23:0] cur_c, sent_c, cur_q, sent_q;
  lutram #(.W(24), .D(256)) u_cur  (.clk, .we(cur_we), .waddr(idx), .wdata({ch[0], ch[1], ch[2]}), .raddr(pal_addr), .rdata(cur_c));
  lutram #(.W(24), .D(256)) u_sent (.clk, .we(pal_ack), .waddr(pal_addr), .wdata(cur_c), .raddr(pal_addr), .rdata(sent_c));
  function automatic logic far(input logic [7:0] a, input logic [7:0] b);
    logic [8:0] d;
    d = {1'b0, a} - {1'b0, b};
    far = d != 9'd0 && d != 9'd1 && d != 9'h1FF;
  endfunction
  always_ff @(posedge clk) begin
    cur_q     <= cur_c;
    sent_q    <= sent_c;
    pal_rgb   <= sent_q;
    pal_diff  <= cur_q != sent_q;
    pal_dirty <= far(cur_q[23:16], sent_q[23:16]) || far(cur_q[15:8], sent_q[15:8]) || far(cur_q[7:0], sent_q[7:0]);
  end
endmodule
`default_nettype wire
