// Sends one of the fixed texts below and fills in the numbers: a printf for escape sequences.
// The operands must stay as they are while `busy` is high.
module term_engine_say
  import clawd_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  logic        go,          // pulse, only while not busy
  input  say_t        text,
  input  logic        lead,        // open the frame first
  input  logic [8:0]  a,
  input  logic [8:0]  b,
  input  logic [23:0] rgb,
  input  logic [15:0] cp,          // Unicode number for SAY_GLYPH
  output logic        busy,
  output logic [7:0]  tx_data,
  output logic        tx_valid,
  input  logic        tx_ready
);
  // ---------------------------------------------------------------- the wording
  // Bytes with bit 7 set are orders: END, a glyph, or a number {1, kind, operand}.
  localparam logic [7:0] E   = 8'h1B, BS = 8'h08, END = 8'h80, GL = 8'hC0;
  localparam logic [7:0] A   = 8'h90, B  = 8'h91;                        // decimal
  localparam logic [7:0] A1  = 8'h98;                                    // decimal, left out if it is 1
  localparam logic [7:0] DR  = 8'h94, DG = 8'h95, DB = 8'h96;            // red, green, blue: decimal
  localparam logic [7:0] HR  = 8'hA4, HG = 8'hA5, HB = 8'hA6;            // ... two hex digits

  // The first ESC \ ends whatever a RESET may have cut off in the middle.
  localparam X_INIT   = {E, 8'h5C, E, "[?1049h", E, "[r", E, "[0m", E, "[2J", E, "[?25l", E, "[?7l", E, "[?1003h", E, "[?1006h",
                         E, "[?1004h", E, "[?2048h", E, "[=11;1u", E, "[?u", E, "]2;CLAWD.OS", E, 8'h5C, END};
  localparam X_DETACH = {E, "[0m", E, "[=0;1u", E, "[?2048l", E, "[?1004l", E, "[?1006l", E, "[?1003l", E, "[?7h",
                         E, "[?25h", E, "]104", E, 8'h5C, E, "[?1049l", END};
  localparam X_BEAT   = {E, "[18t", E, "[5n", END};                      // how large are you, are you there
  localparam X_OPEN   = {E, "[?2026h", END};
  localparam X_CLOSE  = {E, "[?2026l", END};
  localparam X_PAL    = {E, "]4", END};
  localparam X_ITEM   = {";", A, ";#", HR, HG, HB, END};
  localparam X_ST     = {E, 8'h5C, END};
  localparam X_BG0    = {E, "[49m", END};
  localparam X_DCH    = {E, "[", A1, "P", E, "[B", END};
  localparam X_ICH    = {E, "[", A1, "@", E, "[B", END};
  localparam X_SHIFT  = {E, "[", A1, "P", E, "[", B, "G", E, "[", A1, "@", END};
  localparam X_REGION = {E, "[", A, ";", B, "r", END};
  localparam X_SU     = {E, "[", A1, "S", E, "[r", END};
  localparam X_SD     = {E, "[", A1, "T", E, "[r", END};
  localparam X_CUP    = {E, "[", A, ";", B, "H", END};
  localparam X_CUF    = {E, "[", A1, "C", END};
  localparam X_CUD    = {E, "[B", END};
  localparam X_CUDB   = {E, "[B", BS, END};
  localparam X_REP    = {E, "[", A, "b", END};
  localparam X_GLYPH  = {GL, END};
  localparam X_FS     = {E, "[", A, "m", END};
  localparam X_FL     = {E, "[38;5;", A, "m", END};
  localparam X_BS     = {E, "[", B, "m", END};
  localparam X_BL     = {E, "[48;5;", B, "m", END};
  localparam X_FSBS   = {E, "[", A, ";", B, "m", END};
  localparam X_FLBS   = {E, "[38;5;", A, ";", B, "m", END};
  localparam X_FSBL   = {E, "[", A, ";48;5;", B, "m", END};
  localparam X_FLBL   = {E, "[38;5;", A, ";48;5;", B, "m", END};
  localparam X_DF     = {E, "[38;2;", DR, ";", DG, ";", DB, "m", END};
  localparam X_DB     = {E, "[48;2;", DR, ";", DG, ";", DB, "m", END};
  localparam X_DFO    = {E, "[38;2;", DR, ";", DG, ";", DB, END};
  localparam X_DB2    = {";48;2;", DR, ";", DG, ";", DB, "m", END};

  // in the order of say_t
  localparam IMAGE = {X_INIT, X_DETACH, X_BEAT, X_OPEN, X_CLOSE, X_PAL, X_ITEM, X_ST,
                      X_BG0, X_DCH, X_ICH, X_SHIFT, X_REGION, X_SU, X_SD,
                      X_CUP, X_CUF, X_CUD, X_CUDB, X_REP, X_GLYPH,
                      X_FS, X_FL, X_BS, X_BL, X_FSBS, X_FLBS, X_FSBL, X_FLBL, X_DF, X_DB, X_DFO, X_DB2};
  localparam int LEN    = $bits(IMAGE) / 8;
  localparam int NTEXT  = 33;

  // where every text begins: after the END of the one before
  function automatic logic [NTEXT-1:0][8:0] f_start();
    int n;
    n       = 1;
    f_start = '0;
    for (int i = 0; i < LEN; i++)
      if (IMAGE[8*(LEN-1-i) +: 8] == END && n < NTEXT) begin
        f_start[n] = 9'(i + 1);
        n          = n + 1;
      end
  endfunction
  localparam logic [NTEXT-1:0][8:0] START = f_start();

  (* rom_style = "distributed" *) logic [7:0] rom [0:511];
  initial for (int i = 0; i < 512; i++) rom[i] = i < LEN ? IMAGE[8*(LEN-1-i) +: 8] : END;

  // ---------------------------------------------------------------- the speaker
  typedef enum logic [2:0] {S_IDLE, S_FETCH, S_EXEC, S_DEC, S_OUT} state_t;
  state_t      state;
  say_t        next;                 // the text after the frame prologue
  logic        chain;
  logic [8:0]  pc;
  logic [7:0]  op;
  logic [23:0] hold;                 // up to three bytes on their way out
  logic [1:0]  left;
  logic [8:0]  num, unit;
  logic [3:0]  digit;
  logic [1:0]  place;                // 2 hundreds, 1 tens, 0 ones
  logic        shown, room;
  logic [8:0]  val;

  assign busy = state != S_IDLE;
  assign room = !tx_valid || tx_ready;
  assign unit = place[1] ? 9'd100 : 9'd10;

  always_comb
    case (op[2:0])
      3'd0:    val = a;
      3'd1:    val = b;
      3'd4:    val = {1'b0, rgb[23:16]};
      3'd5:    val = {1'b0, rgb[15:8]};
      default: val = {1'b0, rgb[7:0]};
    endcase

  function automatic logic [7:0] hex(input logic [3:0] d);
    hex = d < 4'd10 ? {4'h3, d} : 8'h57 + {4'h0, d};
  endfunction

  always_ff @(posedge clk) begin
    if (tx_ready) tx_valid <= 1'b0;
    case (state)
      S_IDLE:
        if (go) begin
          next  <= text;
          chain <= lead;
          pc    <= lead ? START[SAY_OPEN] : START[text];
          state <= S_FETCH;
        end
      S_FETCH: begin
        op    <= rom[pc];
        pc    <= pc + 1'b1;
        state <= S_EXEC;
      end
      S_EXEC: begin
        state <= S_OUT;
        left  <= 2'd1;
        hold  <= {op, 16'b0};
        if (op == END) begin
          chain <= 1'b0;
          pc    <= START[next];
          state <= chain ? S_FETCH : S_IDLE;
        end else if (op == GL) begin                             // UTF-8
          left <= cp < 16'h0080 ? 2'd1 : cp < 16'h0800 ? 2'd2 : 2'd3;
          hold <= cp < 16'h0080 ? {1'b0, cp[6:0], 16'b0}
                : cp < 16'h0800 ? {3'b110, cp[10:6], 2'b10, cp[5:0], 8'b0}
                : {4'b1110, cp[15:12], 2'b10, cp[11:6], 2'b10, cp[5:0]};
        end else if (op[7:4] == HR[7:4]) begin
          left <= 2'd2;
          hold <= {hex(val[7:4]), hex(val[3:0]), 8'b0};
        end else if (op[7]) begin
          num   <= val;
          digit <= '0;
          place <= 2'd2;
          shown <= 1'b0;
          state <= op[3] && val == 9'd1 ? S_FETCH : S_DEC;
        end
      end
      S_DEC:                                                     // one subtraction per clock
        if (place == 2'd0) begin
          left  <= 2'd1;
          hold  <= {4'h3, num[3:0], 16'b0};
          state <= S_OUT;
        end else if (num >= unit) begin
          num   <= num - unit;
          digit <= digit + 1'b1;
        end else if (!shown && digit == 4'd0) place <= place - 1'b1;
        else if (room) begin
          tx_valid <= 1'b1;
          tx_data  <= {4'h3, digit};
          shown    <= 1'b1;
          digit    <= '0;
          place    <= place - 1'b1;
        end
      default:                                                   // S_OUT
        if (room) begin
          tx_valid <= 1'b1;
          tx_data  <= hold[23:16];
          hold     <= {hold[15:0], 8'b0};
          left     <= left - 1'b1;
          if (left == 2'd1) state <= S_FETCH;
        end
    endcase
    if (rst) begin
      state    <= S_IDLE;
      tx_valid <= 1'b0;
    end
  end
endmodule
