// Input controller: buttons with gestures, slide switches, keyboard and mouse become
// one virtual pad and one stream of events. HARDWARE.md section 15.
`default_nettype none
module input_ctrl
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        tick,
  input  logic        ms,
  input  logic [3:0]  btn_raw,
  input  logic [3:0]  sw_raw,
  input  key_t        key,
  input  mouse_t      mouse,
  input  logic        kbd_ext,
  input  logic        present
);
  localparam logic [9:0] LONG_MS   = 10'd800;
  localparam logic [8:0] DOUBLE_MS = 9'd300;

  // ------------------------------------------------------- buttons and switches
  logic [3:0] btn, btn_chg, sw, sw_chg;
  input_ctrl_debounce #(.N(8)) u_deb (.clk, .rst, .ms, .raw({sw_raw, btn_raw}), .level({sw, btn}), .changed({sw_chg, btn_chg}));

  // ------------------------------------------------------------------- gestures
  logic [3:0] used;                 // this press already belongs to a gesture
  logic [3:0] held;                 // long press or combination in force
  logic [9:0] hold_ms;              // time since the set of pressed buttons changed
  logic [8:0] gap_ms;               // time since the last short press ended
  logic [3:0] last;                 // the button of that short press, one-hot
  logic [3:0] ev_short, ev_double;
  logic       ev_long, ev_combo;
  logic [1:0] long_id;
  logic [3:0] combo_mask;
  logic       single;
  assign single = (btn & (btn - 1'b1)) == 4'd0;

  always_ff @(posedge clk) begin
    ev_short  <= '0;
    ev_double <= '0;
    ev_long   <= 1'b0;
    ev_combo  <= 1'b0;
    if (ms) begin
      if (hold_ms != LONG_MS)  hold_ms <= hold_ms + 1'b1;
      if (gap_ms != DOUBLE_MS) gap_ms <= gap_ms + 1'b1;
      if (hold_ms == LONG_MS - 1'b1 && |(btn & ~used)) begin
        ev_long    <= single;
        ev_combo   <= !single;
        long_id    <= {btn[3] | btn[2], btn[3] | btn[1]};
        combo_mask <= btn;
        used       <= used | btn;
        held       <= held | btn;
      end
    end
    if (|btn_chg) begin
      hold_ms <= '0;
      for (int i = 0; i < 4; i++)
        if (btn_chg[i]) begin
          held[i] <= 1'b0;
          used[i] <= 1'b0;
          if (btn[i]) begin                            // pressed
            if (last[i] && gap_ms != DOUBLE_MS) begin
              ev_double[i] <= 1'b1;
              used[i]      <= 1'b1;
            end
            last <= '0;
          end else if (!used[i]) begin                 // released without a gesture
            ev_short[i] <= 1'b1;
            last        <= 4'd1 << i;
            gap_ms      <= '0;
          end
        end
    end
    if (rst) begin
      used    <= '0;
      held    <= '0;
      last    <= '0;
      hold_ms <= LONG_MS;
      gap_ms  <= DOUBLE_MS;
    end
  end

  // --------------------------------------------------------------- keys -> pad
  logic [15:0] btnmap;
  logic [5:0]  keyhold;
  logic [7:0]  kb, pad_key, pad_btn, pad_now, pad_old, key_until, acc_p, acc_r, pad_q, padp_q, padr_q;
  logic [5:0]  left [0:7];          // ticks until a key without release events lets go
  logic [7:0]  lower;               // key code in lower case
  logic        k_valid, k_down, k_hold, k_all;

  assign lower = (!key.special && key.code >= 8'h41 && key.code <= 8'h5A) ? key.code | 8'h20 : key.code;

  always_ff @(posedge clk) begin
    k_valid <= key.valid;
    k_down  <= key.down;
    k_hold  <= key.down && !key.up;                    // a release event will follow
    k_all   <= key.special && key.code == 8'd0;        // terminal lost the focus: let go of everything
    kb      <= '0;
    if (key.special)
      case (key.code)
        8'd1:    kb <= 8'(PB_UP);
        8'd2:    kb <= 8'(PB_DOWN);
        8'd3:    kb <= 8'(PB_RIGHT);
        8'd4:    kb <= 8'(PB_LEFT);
        default: ;
      endcase
    else
      case (lower)
        "w":                          kb <= 8'(PB_UP);
        "s":                          kb <= 8'(PB_DOWN);
        "d":                          kb <= 8'(PB_RIGHT);
        "a":                          kb <= 8'(PB_LEFT);
        " ", 8'd13, "z", "j":         kb <= 8'(PB_A);
        "x", "k", 8'd27, 8'd127:      kb <= 8'(PB_B);
        8'd9, "m", "i":               kb <= 8'(PB_MENU);
        "c", "l", "e":                kb <= 8'(PB_X);
        default: ;
      endcase
    for (int i = 0; i < 8; i++) begin
      if (tick && pad_key[i] && !key_until[i]) begin
        left[i] <= left[i] - 1'b1;
        if (left[i] <= 6'd1) pad_key[i] <= 1'b0;
      end
      if (k_valid && (kb[i] || k_all)) begin
        pad_key[i]   <= k_down;
        key_until[i] <= k_hold;
        left[i]      <= keyhold;
      end
    end
    if (rst || !present) pad_key <= '0;
  end

  always_comb begin
    pad_btn = '0;
    for (int i = 0; i < 4; i++)
      if (btn[i] && !btnmap[i*4+3]) pad_btn[btnmap[i*4 +: 3]] = 1'b1;
  end

  always_ff @(posedge clk) begin
    pad_now <= pad_key | pad_btn;
    pad_old <= pad_now;
    acc_p   <= acc_p | (pad_now & ~pad_old);
    acc_r   <= acc_r | (~pad_now & pad_old);
    if (tick) begin
      pad_q  <= pad_now | acc_p;                       // a tap shorter than a tick still counts
      padp_q <= acc_p;
      padr_q <= acc_r;
      acc_p  <= pad_now & ~pad_old;
      acc_r  <= ~pad_now & pad_old;
    end
    if (rst) begin
      pad_now <= '0;
      pad_old <= '0;
      acc_p   <= '0;
      acc_r   <= '0;
      pad_q   <= '0;
      padp_q  <= '0;
      padr_q  <= '0;
    end
  end

  // -------------------------------------------------------------- mouse, switches
  logic [7:0] mx;
  logic [6:0] my;
  logic [2:0] mb, m_acc, m_q;       // buttons; {wheel down, wheel up, moved}
  logic [3:0] sw_acc, sw_q;
  logic [2:0] m_new;
  logic [1:0] click_id;
  assign m_new = mouse.valid ? {mouse.wheel_dn, mouse.wheel_up, mouse.x != mx || mouse.y != my} : 3'b0;

  always_ff @(posedge clk) begin
    m_acc  <= m_acc | m_new;
    sw_acc <= sw_acc | sw_chg;
    if (tick) begin
      m_q    <= m_acc;
      sw_q   <= sw_acc;
      m_acc  <= m_new;
      sw_acc <= sw_chg;
    end
    if (mouse.valid) begin
      mx <= mouse.x;
      my <= mouse.y;
      for (int i = 0; i < 3; i++)
        if (mouse.button == 2'(i)) mb[i] <= (mb[i] || mouse.down) && !mouse.up;
      if (mouse.down) click_id <= mouse.button;
    end
    if (!present) mb <= '0;
    if (rst) begin
      mx       <= 8'd80;
      my       <= 7'd48;
      mb       <= '0;
      m_acc    <= '0;
      m_q      <= '0;
      sw_acc   <= '0;
      sw_q     <= '0;
      click_id <= '0;
    end
  end

  // ------------------------------------------------------------------ dispatcher
  localparam int NEV = 17;
  logic                  was_present;
  logic [NEV-1:0]        set;
  logic [NEV-1:0][15:0]  code;
  logic                  key_ev;
  logic [15:0]           key_code, head;
  logic                  r_hit, pop;
  logic [4:0]            r_addr;

  always_ff @(posedge clk) begin
    was_present <= present && !rst;
    key_ev      <= key.valid && key.down && !key.rep;
    key_code    <= {4'(EV_KEY), 3'b0, key.special, lower};
  end
  always_comb begin
    set  = '0;
    code = '0;
    set[0]  = key_ev;                 code[0] = key_code;
    set[1]  = present != was_present; code[1] = {4'(EV_CONN), 11'b0, was_present};
    set[2]  = ev_long;                code[2] = {4'(EV_LONG), 10'b0, long_id};
    set[3]  = ev_combo;               code[3] = {4'(EV_COMBO), 8'b0, combo_mask};
    set[4]  = mouse.valid && mouse.down; code[4] = {4'(EV_CLICK), 10'b0, click_id};
    for (int i = 0; i < 4; i++) begin
      set[5+i]  = ev_short[i];        code[5+i]  = {4'(EV_BTN), 12'(i)};
      set[9+i]  = ev_double[i];       code[9+i]  = {4'(EV_DOUBLE), 12'(i)};
      set[13+i] = sw_chg[i];          code[13+i] = {4'(EV_SWITCH), 4'b0, 4'(i), 3'b0, sw[i]};
    end
  end
  assign pop = r_hit && r_addr == A_INP_EVT[4:0];
  input_ctrl_events #(.N(NEV)) u_events (.clk, .rst, .set, .code, .pop, .head);

  // -------------------------------------------------------------------- registers
  logic [15:0] rd2;
  always_ff @(posedge clk) begin
    r_hit  <= bus.re && bus.addr[15:5] == B_INP[15:5];
    r_addr <= bus.addr[4:0];
    rd2    <= '0;
    if (r_hit)
      case (r_addr)
        A_INP_PAD[4:0]:     rd2 <= {8'b0, pad_q};
        A_INP_PADP[4:0]:    rd2 <= {8'b0, padp_q};
        A_INP_PADR[4:0]:    rd2 <= {8'b0, padr_q};
        A_INP_EVT[4:0]:     rd2 <= head;
        A_INP_SW[4:0]:      rd2 <= {8'b0, sw_q, sw};
        A_INP_BTN[4:0]:     rd2 <= {8'b0, held, btn};
        A_INP_BTNMAP[4:0]:  rd2 <= btnmap;
        A_INP_MX[4:0]:      rd2 <= {8'b0, mx};
        A_INP_MY[4:0]:      rd2 <= {9'b0, my};
        A_INP_MB[4:0]:      rd2 <= {5'b0, m_q, 5'b0, mb};
        A_INP_KEYHOLD[4:0]: rd2 <= {10'b0, keyhold};
        default:            rd2 <= '0;
      endcase
    rdata <= rd2;
    if (bus.we && bus.addr == A_INP_BTNMAP)  btnmap  <= bus.wdata;
    if (bus.we && bus.addr == A_INP_KEYHOLD) keyhold <= bus.wdata[5:0];
    if (rst) begin
      btnmap  <= 16'h4510;
      keyhold <= 6'd5;
      r_hit   <= 1'b0;
    end
  end

  wire unused_in = &{1'b0, kbd_ext};
endmodule
`default_nettype wire
