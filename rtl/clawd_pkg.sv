// CLAWD.OS - types and constants shared by all modules
`ifndef CLAWD_PKG_SV
`define CLAWD_PKG_SV
package clawd_pkg;

  // Screen geometry: one terminal cell shows two pixels, one above the other
  localparam int COLS  = 160;  // terminal columns used
  localparam int ROWS  = 50;   // terminal rows used
  localparam int VROWS = 48;   // rows that show the pixel view
  localparam int VW    = 160;  // view width in pixels
  localparam int VH    = 96;   // view height in pixels

  localparam int BUS_LAT = 3;  // clocks from bus.re to rdata inside a module
  localparam int NCLI    = 4;  // readers of the tile RAM
  localparam int CLI_COMP = 0, CLI_ENT = 1, CLI_PART = 2, CLI_PATH = 3;

  // Script bus: one access per clock, fixed latency, no wait states
  typedef struct packed {
    logic        we;
    logic        re;
    logic [15:0] addr;
    logic [15:0] wdata;
  } bus_t;

  // Map descriptor, sizes in tiles
  typedef struct packed {
    logic [13:0] base;
    logic        wrap;
    logic [6:0]  h;
    logic [7:0]  w;
  } mapdesc_t;

  // One pixel drawn by an engine, in world coordinates
  typedef struct packed {
    logic               valid;
    logic signed [11:0] x;
    logic signed [11:0] y;
    logic [5:0]         color;
  } plot_t;

  // Camera registers as currently set by the scripts
  typedef struct packed {
    logic signed [11:0] cam_x;
    logic signed [11:0] cam_y;
    logic [3:0]         map;
  } view_t;

  // One key event from the terminal
  typedef struct packed {
    logic       valid;
    logic       down;     // press
    logic       rep;      // auto-repeat (down is also set)
    logic       up;       // release, only with kbd_ext
    logic       special;  // code is 1 up, 2 down, 3 right, 4 left
    logic [7:0] code;     // ASCII otherwise
  } key_t;

  // One mouse report from the terminal, position in view pixels
  typedef struct packed {
    logic       valid;
    logic       down;
    logic       up;
    logic       wheel_up;
    logic       wheel_dn;
    logic [1:0] button;   // 0 left, 1 middle, 2 right
    logic [7:0] x;
    logic [6:0] y;
  } mouse_t;

  // One pixel on its way through the compositor, in screen coordinates
  typedef struct packed {
    logic               valid;
    logic               tex;      // the colour comes from graphics memory
    logic               solid;    // pixel value 0 is drawn as colour 0 instead of being transparent
    logic               white;    // opaque pixels are drawn white
    logic [13:0]        row;      // graphics row
    logic [2:0]         nib;      // pixel inside that row, 0 = left
    logic [4:0]         pal;
    logic signed [11:0] x;
    logic signed [11:0] y;
    logic [5:0]         color;    // used without tex
  } pix_t;

  // One picture for the blitter, held until it is done
  typedef struct packed {
    logic [13:0]        base;     // graphics row of the frame
    logic [2:0]         ww;       // width in 8-pixel words
    logic [7:0]         h;
    logic [4:0]         pal;
    logic signed [11:0] left;     // screen x of the left edge
    logic signed [11:0] feet;     // screen y of the first row below the picture
    logic               flipx;
    logic               flipy;
    logic               x2;
    logic               ghost;    // every other pixel, in a pattern that is tied to the world ...
    logic               gpar;     // ... by the lowest bit of the camera
    logic               white;
    logic               rect;     // plain rectangle rw x h in `color`
    logic [5:0]         color;
    logic [7:0]         rw;
    logic [15:0]        pose;     // {split row, stretch, sway, tilt}
  } blit_t;

  // Terminal cell kinds
  localparam logic [1:0] CK_PIXEL = 2'd0;  // {top[7:0], bottom[7:0]}
  localparam logic [1:0] CK_GLYPH = 2'd1;  // {code[11:0], style[3:0]}
  localparam logic [1:0] CK_CONT  = 2'd2;  // right half of a wide glyph
  localparam logic [1:0] CK_NONE  = 2'd3;  // unknown

  // Everything the FPGA says to the terminal; the wording is in term_engine_say.sv.
  // The order of SAY_FS .. SAY_FLBL matters: {two colours, long background, long foreground}.
  typedef enum logic [5:0] {
    SAY_INIT, SAY_DETACH, SAY_BEAT, SAY_OPEN, SAY_CLOSE,              // session, frame brackets
    SAY_PAL, SAY_ITEM, SAY_ST,                                        // palette
    SAY_BG0, SAY_DCH, SAY_ICH, SAY_SHIFT, SAY_REGION, SAY_SU, SAY_SD, // scrolling
    SAY_CUP, SAY_CUF, SAY_CUD, SAY_CUDB, SAY_REP, SAY_GLYPH,          // cursor and text
    SAY_FS, SAY_FL, SAY_BS, SAY_BL, SAY_FSBS, SAY_FLBS, SAY_FSBL, SAY_FLBL, // indexed colours
    SAY_DF, SAY_DB, SAY_DFO, SAY_DB2                                  // direct colours
  } say_t;

  // Hardwired palette entries
  localparam logic [5:0] C_INK = 6'd0, C_WHITE = 6'd47, C_SKY0 = 6'd48, C_SKY4 = 6'd52,
                         C_HILLF = 6'd53, C_HILLN = 6'd54, C_STAR = 6'd55;

  // Cheap texture hash, no multiplier
  function automatic logic [15:0] hash8x(input logic [15:0] x, input logic [15:0] y);
    logic [15:0] a, b, c, d;
    a = x ^ {y[8:0], y[15:9]};
    b = a + {a[12:0], 3'b000};
    c = b ^ (b >> 5);
    d = c + {c[11:0], 4'b0000};
    hash8x = d ^ (d >> 7);
  endfunction

  // 4 x 4 ordered dither threshold
  function automatic logic [3:0] bayer(input logic [1:0] x, input logic [1:0] y);
    case ({y, x})
      4'h0: bayer = 4'd0;   4'h1: bayer = 4'd8;   4'h2: bayer = 4'd2;   4'h3: bayer = 4'd10;
      4'h4: bayer = 4'd12;  4'h5: bayer = 4'd4;   4'h6: bayer = 4'd14;  4'h7: bayer = 4'd6;
      4'h8: bayer = 4'd3;   4'h9: bayer = 4'd11;  4'hA: bayer = 4'd1;   4'hB: bayer = 4'd9;
      4'hC: bayer = 4'd15;  4'hD: bayer = 4'd7;   4'hE: bayer = 4'd13;  default: bayer = 4'd5;
    endcase
  endfunction

endpackage
`endif
