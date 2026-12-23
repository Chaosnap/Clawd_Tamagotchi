// Turns the byte stream of the terminal into key, mouse and session events.
// HARDWARE.md section 15. Plain bytes, CSI and SS3 sequences, the kitty keyboard
// protocol, SGR mouse reports, size reports. Broken input is dropped, never trusted.
`default_nettype none
module term_input
  import clawd_pkg::*;
(
  input  logic       clk,
  input  logic       rst,
  input  logic       ms,         // 1 kHz pulse
  input  logic       rx_valid,
  input  logic [7:0] rx_data,
  input  logic       cmd_detach, // detach requested by a script
  output key_t       key,
  output mouse_t     mouse,
  output logic       present,
  output logic       connect,    // pulse: initialise the terminal
  output logic       detach,     // pulse: restore the terminal
  output logic       heartbeat,
  output logic       kbd_ext,
  output logic [8:0] cols,
  output logic [7:0] rows
);
  localparam logic [6:0]  ESC_MS     = 7'd50;     // a lone ESC is the escape key
  localparam logic [6:0]  STALL_MS   = 7'd100;    // an unfinished sequence is dropped
  localparam logic [12:0] SILENCE_MS = 13'd5000;  // no sign of life: the terminal is gone
  localparam logic [9:0]  BEAT_MS    = 10'd999;
  localparam logic [7:0]  SIZE_MS    = 8'd150;    // wait this long for the first size report

  // ------------------------------------------------------------ sequence parser
  typedef enum logic [2:0] {P_GROUND, P_ESC, P_CSI, P_SS3, P_STR, P_STRESC} pstate_t;
  pstate_t     st;
  logic [6:0]  quiet;                             // ms since the last byte
  logic [7:0]  prefix;                            // '<', '=', '>', '?' or 0
  logic        odd;                               // intermediate bytes: not for us
  logic [1:0]  par, sub;                          // number of the parameter and its part, up to 3
  logic [11:0] num, p0, p1, p2, dec;
  logic [1:0]  pev;                               // event type: 1 press, 2 repeat, 3 release
  logic        pev_given;
  logic        store;
  // pulses to the second stage
  logic        g_plain, g_esc, g_csi, g_ss3;
  logic [7:0]  g_byte;

  assign dec   = num > 12'd408 ? 12'd4095 : {num[8:0], 3'b0} + {num[10:0], 1'b0} + {8'b0, rx_data[3:0]};
  assign store = rx_valid && st == P_CSI && (rx_data == ";" || rx_data == ":" || rx_data[7:6] == 2'b01);

  always_ff @(posedge clk) begin
    g_plain <= 1'b0;
    g_esc   <= 1'b0;
    g_csi   <= 1'b0;
    g_ss3   <= 1'b0;
    if (ms && quiet != 7'd127) quiet <= quiet + 1'b1;
    if (store) begin
      if (sub == 2'd0)
        case (par)
          2'd0:    p0 <= num;
          2'd1:    p1 <= num;
          2'd2:    p2 <= num;
          default: ;
        endcase
      if (par == 2'd1 && sub == 2'd1) begin
        pev       <= num[1:0];
        pev_given <= 1'b1;
      end
      num <= '0;
    end
    if (rx_valid) begin
      quiet  <= '0;
      g_byte <= rx_data;
      if (rx_data == 8'h1B && st != P_STR) begin
        if (st == P_ESC) g_esc <= 1'b1;           // ESC ESC: the first one was the key
        st <= P_ESC;
      end else
        case (st)
          P_GROUND: g_plain <= 1'b1;
          P_ESC:
            case (rx_data)
              "[": begin
                st        <= P_CSI;
                prefix    <= '0;
                odd       <= 1'b0;
                par       <= '0;
                sub       <= '0;
                num       <= '0;
                p0        <= '0;
                p1        <= '0;
                p2        <= '0;
                pev       <= 2'd1;
                pev_given <= 1'b0;
              end
              "O":                     st <= P_SS3;
              "P", "]", "_", "^", "X": st <= P_STR;     // text replies: swallowed up to their end
              default:                 st <= P_GROUND;  // Alt combinations and the like
            endcase
          P_SS3: begin
            g_ss3 <= 1'b1;
            st    <= P_GROUND;
          end
          P_CSI:
            if (rx_data >= "0" && rx_data <= "9") num <= dec;
            else if (rx_data == ":") sub <= (&sub) ? sub : sub + 1'b1;
            else if (rx_data == ";") begin
              par <= (&par) ? par : par + 1'b1;
              sub <= '0;
            end
            else if (rx_data[7:2] == 6'b001111) prefix <= rx_data;
            else if (rx_data[7:4] == 4'h2) odd <= 1'b1;
            else begin
              st <= P_GROUND;
              g_csi <= rx_data[7:6] == 2'b01 && rx_data != 8'h7F && !odd;
            end
          P_STR:
            if (rx_data == 8'h07) st <= P_GROUND;
            else if (rx_data == 8'h1B) st <= P_STRESC;
          default: st <= P_GROUND;                      // P_STRESC: backslash ends the text
        endcase
    end else if (st == P_ESC && quiet >= ESC_MS) begin
      g_esc <= 1'b1;
      st    <= P_GROUND;
    end else if (st != P_GROUND && quiet >= STALL_MS) st <= P_GROUND;
    if (rst) begin
      st    <= P_GROUND;
      quiet <= '0;
    end
  end

  // ------------------------------------------------------------- interpretation
  // One event per clock: a key with modifiers, a mouse report, a size, or just a sign of life.
  logic        k_v, k_special, k_plain, k_all, s_v, m_v, seen, ext;
  logic [7:0]  k_code;
  logic [1:0]  k_ev;
  logic [2:0]  k_mod;                             // {super, ctrl, alt}
  logic [8:0]  s_cols;
  logic [7:0]  s_rows;
  logic [7:0]  m_b;
  logic        m_rel;
  logic [11:0] m_x, m_y, mods;
  logic        csi_key, arrow;
  assign mods    = p1 == 12'd0 ? 12'd0 : p1 - 1'b1;
  assign arrow   = g_byte >= "A" && g_byte <= "D";
  assign csi_key = prefix == 8'd0 && (arrow || (g_byte == "u" && p0 < 12'd128 && p0 != 12'd0));

  always_ff @(posedge clk) begin
    k_v  <= 1'b0;
    k_all <= 1'b0;
    s_v  <= 1'b0;
    m_v  <= 1'b0;
    ext  <= 1'b0;
    seen <= g_plain || g_esc || g_csi || g_ss3;
    k_ev      <= 2'd1;
    k_mod     <= '0;
    k_special <= 1'b0;
    k_plain   <= 1'b1;                            // no release event will follow
    if (g_plain) begin
      k_v    <= g_byte < 8'h80 && g_byte != 8'h00;
      k_code <= g_byte;
      if (g_byte == 8'h08) k_code <= 8'h7F;
      else if (g_byte == 8'h0A) k_code <= 8'h0D;
      else if (g_byte < 8'h20 && g_byte != 8'h09 && g_byte != 8'h0D) begin
        k_code <= {3'b011, g_byte[4:0]};          // Ctrl and a letter
        k_mod  <= 3'b010;
      end
    end
    if (g_esc) begin
      k_v    <= 1'b1;
      k_code <= 8'h1B;
    end
    if (g_ss3 && arrow) begin
      k_v       <= 1'b1;
      k_special <= 1'b1;
      k_code    <= {5'b0, g_byte[2:0]};           // A..D = up, down, right, left
    end
    if (g_csi) begin
      if (csi_key) begin
        k_v       <= pev != 2'd0;
        k_special <= arrow;
        k_code    <= arrow ? {5'b0, g_byte[2:0]} : p0 == 12'd8 ? 8'h7F : {1'b0, p0[6:0]};
        k_ev      <= pev;
        k_mod     <= mods[3:1];
        k_plain   <= !(kbd_ext || pev_given);
        ext       <= pev_given;
      end
      if (prefix == 8'd0 && g_byte == "O") k_all <= 1'b1;                   // the window lost the focus
      if (prefix == 8'd0 && g_byte == "t" && (p0 == 12'd8 || p0 == 12'd48)) begin
        s_v    <= p1 != 12'd0 && p2 != 12'd0;
        s_rows <= p1 > 12'd255 ? 8'd255 : p1[7:0];
        s_cols <= p2 > 12'd511 ? 9'd511 : p2[8:0];
      end
      if (prefix == "?" && g_byte == "u") ext <= p0[1];                     // keyboard flags: reports releases
      if (prefix == "<" && (g_byte == "M" || g_byte == "m")) begin
        m_v   <= p0 < 12'd128 && p1 != 12'd0 && p2 != 12'd0;
        m_b   <= p0[7:0];
        m_rel <= g_byte == "m";
        m_x   <= p1;
        m_y   <= p2;
      end
    end
    if (rst) seen <= 1'b0;
  end

  // -------------------------------------------------------------------- session
  logic        alive, away;                       // away: detached by the user, only a key brings us back
  logic        press, quit, redraw, wake;
  logic [12:0] silence;
  logic [9:0]  beat;
  logic [7:0]  size_wait;
  assign press  = k_v && k_ev == 2'd1;
  assign quit   = present && press && k_mod == 3'b010 && (k_code == "q" || k_code == "c");
  assign redraw = present && press && k_mod == 3'b010 && k_code == "l";
  assign wake   = !alive && (away ? press : seen);

  always_ff @(posedge clk) begin
    connect   <= 1'b0;
    detach    <= 1'b0;
    heartbeat <= 1'b0;
    if (ms) begin
      beat <= beat == BEAT_MS ? '0 : beat + 1'b1;
      if (beat == BEAT_MS && !away) heartbeat <= 1'b1;
      if (silence != SILENCE_MS) silence <= silence + 1'b1;
      if (size_wait != SIZE_MS)  size_wait <= size_wait + 1'b1;
    end
    if (seen) silence <= '0;
    if (ext) kbd_ext <= 1'b1;
    if (s_v) begin
      cols <= s_cols;
      rows <= s_rows;
      if (present && (cols != s_cols || rows != s_rows)) connect <= 1'b1;
    end
    if (wake) begin                               // first ask for the size, then draw
      alive     <= 1'b1;
      away      <= 1'b0;
      size_wait <= '0;
      heartbeat <= !s_v;
      beat      <= '0;
    end
    if (alive && !present && (s_v || size_wait == SIZE_MS)) begin
      present <= 1'b1;
      connect <= 1'b1;
    end
    if (wake && s_v) begin
      present <= 1'b1;
      connect <= 1'b1;
    end
    if (redraw) connect <= 1'b1;
    if (alive && silence == SILENCE_MS && !seen) begin
      alive   <= 1'b0;
      present <= 1'b0;
      kbd_ext <= 1'b0;
    end
    if (quit || (cmd_detach && present)) begin
      detach  <= 1'b1;
      connect <= 1'b0;
      alive   <= 1'b0;
      present <= 1'b0;
      kbd_ext <= 1'b0;
      away    <= 1'b1;
    end
    if (rst) begin
      alive     <= 1'b0;
      present   <= 1'b0;
      away      <= 1'b0;
      kbd_ext   <= 1'b0;
      silence   <= '0;
      beat      <= '0;
      size_wait <= '0;
      cols      <= 9'(COLS);
      rows      <= 8'(ROWS);
    end
  end

  // ----------------------------------------------------------- events for the game
  always_ff @(posedge clk) begin
    key         <= '0;
    key.special <= k_special;
    key.code    <= k_code;
    if (present && k_v && !quit) begin
      key.valid <= k_ev == 2'd3 || k_mod == 3'b000;         // releases always count
      key.down  <= k_ev != 2'd3;
      key.rep   <= k_ev == 2'd2;
      key.up    <= k_ev == 2'd3 || (k_ev == 2'd1 && k_plain);
    end
    if (present && k_all) begin
      key.valid   <= 1'b1;
      key.up      <= 1'b1;
      key.special <= 1'b1;
      key.code    <= 8'd0;
    end
    if (rst) key.valid <= 1'b0;
  end

  // Terminal cell -> view pixel; the view is centred in larger windows
  logic [8:0]         ox;
  logic [7:0]         oy;
  logic signed [12:0] vx, vy;
  logic               m_v2, m_rel2;
  logic [7:0]         m_b2;
  always_ff @(posedge clk) begin
    ox <= cols > 9'(COLS) ? (cols - 9'(COLS)) >> 1 : 9'd0;
    oy <= rows > 8'(ROWS) ? (rows - 8'(ROWS)) >> 1 : 8'd0;
    vx <= $signed({1'b0, m_x}) - 13'sd1 - $signed({4'b0, ox});
    vy <= $signed({1'b0, m_y}) - 13'sd1 - $signed({5'b0, oy});
    {m_v2, m_rel2, m_b2} <= {m_v && present && !rst, m_rel, m_b};
    mouse          <= '0;
    mouse.valid    <= m_v2;
    mouse.button   <= m_b2[1:0];
    mouse.down     <= m_v2 && !m_rel2 && m_b2[6:5] == 2'b00 && m_b2[1:0] != 2'd3;
    mouse.up       <= m_v2 && m_rel2 && !m_b2[6];
    mouse.wheel_up <= m_v2 && m_b2[6] && m_b2[1:0] == 2'd0;
    mouse.wheel_dn <= m_v2 && m_b2[6] && m_b2[1:0] == 2'd1;
    mouse.x        <= vx < 0 ? 8'd0 : vx > 13'sd159 ? 8'd159 : vx[7:0];
    mouse.y        <= vy < 0 ? 7'd0 : vy > 13'sd47 ? 7'd94 : {vy[5:0], 1'b0};
  end

  wire unused_ti = &{1'b0, mods[11:4], mods[0], vx[12:8], vy[12:6], m_b2[7], m_b2[4:2]};   // m_b2[4:2]: Shift, Alt, Ctrl
endmodule
`default_nettype wire
