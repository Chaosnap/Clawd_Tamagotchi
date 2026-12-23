// RGB and mono LED animation engine: patterns, gamma and PWM in hardware, so the
// board stays alive with no script and no terminal. HARDWARE.md section 16.
//
// After every tick one small datapath walks through 4 RGB channels and 4 mono LEDs:
// phase -> weight -> colour mix -> brightness -> gamma -> master limit -> duty cycle.
`default_nettype none
module led_engine
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int CLK_MHZ = 80
) (
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        tick,
  input  logic [31:0] rng,
  output logic [3:0]  led,
  output logic [3:0]  rgb_r,
  output logic [3:0]  rgb_g,
  output logic [3:0]  rgb_b
);
  // ----------------------------------------------------------------- registers
  logic        hit, hit1;
  logic [4:0]  addr1;
  logic [15:0] rd_bus, rd1, word;
  logic [4:0]  eaddr;
  logic [7:0]  master;
  assign hit = bus.addr[15:5] == B_LED[15:5];
  lutram #(.W(16), .D(32)) u_regs_a (.clk, .we(bus.we && hit), .waddr(bus.addr[4:0]), .wdata(bus.wdata), .raddr(addr1), .rdata(rd_bus));
  lutram #(.W(16), .D(32)) u_regs_b (.clk, .we(bus.we && hit), .waddr(bus.addr[4:0]), .wdata(bus.wdata), .raddr(eaddr), .rdata(word));
  always_ff @(posedge clk) begin
    addr1 <= bus.addr[4:0];
    hit1  <= bus.re && hit;
    rd1   <= !hit1 ? '0 : addr1 == A_LED_MASTER[4:0] ? {8'h00, master} : addr1 < 5'd20 ? rd_bus : '0;
    rdata <= rd1;
    if (bus.we && bus.addr == A_LED_MASTER) master <= bus.wdata[7:0];
    if (rst) begin
      master <= 8'd64;
      hit1   <= 1'b0;
    end
  end

  // ------------------------------------------------------------------ sequencer
  typedef enum logic [3:0] {S_IDLE, S_W0, S_W1, S_W2, S_W3, S_PHASE, S_SHAPE, S_WEIGHT, S_MIX, S_BRIGHT, S_GAMMA, S_LIMIT, S_STORE} state_t;
  state_t     st;
  logic [2:0] item;            // 0..3 RGB channels, 4..7 mono LEDs
  logic [1:0] comp;            // red, green, blue
  logic [1:0] wait3;           // the multiplier needs three clocks
  logic [15:0] mode, ca, cb;
  logic [7:0]  bright, offs;
  logic [9:0]  phase [0:7];
  logic [7:0]  spark [0:7];    // state of the random patterns
  logic [7:0]  ph, ramp, w, sp;
  logic [3:0]  pat;
  logic        mono;
  logic [9:0]  duty [0:15];

  assign mono = item[2];

  // LUT RAM address of the word that is needed next
  always_comb begin
    case (st)
      S_W1:    eaddr = {1'b0, item[1:0], 2'd1};
      S_W2:    eaddr = {1'b0, item[1:0], 2'd2};
      S_W3:    eaddr = {1'b0, item[1:0], 2'd3};
      default: eaddr = mono ? {3'b100, item[1:0]} : {1'b0, item[1:0], 2'd0};
    endcase
  end

  // One component of an RGB565 colour as 8 bits
  function automatic logic [7:0] part(input logic [15:0] c, input logic [1:0] k);
    case (k)
      2'd0:    part = {c[15:11], c[15:13]};
      2'd1:    part = {c[10:5], c[10:9]};
      default: part = {c[4:0], c[4:2]};
    endcase
  endfunction
  // Red part of the hue wheel; green and blue are the same curve, shifted by a third
  function automatic logic [7:0] wheel(input logic [7:0] h);
    if (h < 8'd85)       wheel = 8'd255 - ({h[6:0], 1'b0} + h);
    else if (h < 8'd171) wheel = 8'd0;
    else                 wheel = {h[6:0] - 7'd43, 1'b0} + (h - 8'd171);   // 3 * (h - 171)
  endfunction

  // Shared multiplier: value = B + (A - B) * w / 256, then brightness, square, master limit.
  // 255 counts as 256, so that full scale stays full scale.
  logic signed [10:0] ma, mb;
  logic [7:0]         v;
  logic [9:0]         g;
  logic signed [12:0] mixed;
  logic signed [10:0] ma_q, mb_q;
  (* use_dsp = "yes" *) logic signed [21:0] mp;
  always_ff @(posedge clk) begin
    ma_q <= ma;
    mb_q <= mb;
    mp   <= ma_q * mb_q;
  end

  logic [7:0] col_a, col_b, hue;
  assign hue = ph + (comp == 2'd0 ? 8'd0 : comp == 2'd1 ? 8'd171 : 8'd86);
  always_comb begin
    if (mono) begin
      col_a = {mode[7:3], mode[7:5]};
      col_b = 8'd0;
    end else if (pat == RP_RAINBOW[3:0]) begin
      col_a = wheel(hue);
      col_b = 8'd0;
    end else begin
      col_a = part(ca, comp);
      col_b = part(cb, comp);
    end
  end

  assign mixed = $signed({5'b0, col_b}) + 13'(mp >>> 8);
  always_comb begin
    case (st)
      S_MIX:    begin ma = $signed({3'b0, col_a}) - $signed({3'b0, col_b}); mb = $signed({3'b0, w} + 11'(w[7])); end
      S_BRIGHT: begin ma = $signed({3'b0, v}); mb = $signed({3'b0, bright} + 11'(bright[7])); end
      S_GAMMA:  begin ma = $signed({3'b0, v}); mb = $signed({3'b0, v}); end
      default:  begin ma = $signed({1'b0, g}); mb = $signed({3'b0, master} + 11'(master[7])); end
    endcase
  end
  logic [15:0] sum_ph;
  assign sum_ph = {6'b0, phase[item]} + {8'b0, mode[15:8]};

  always_ff @(posedge clk) begin
    wait3 <= wait3 + 1'b1;
    case (st)
      S_IDLE: if (tick) begin
        item <= '0;
        st   <= S_W0;
      end
      S_W0: begin
        mode   <= word;
        bright <= 8'hFF;
        offs   <= '0;
        if (mono) st <= S_PHASE;
        else      st <= S_W1;
      end
      S_W1: begin ca <= word; st <= S_W2; end
      S_W2: begin cb <= word; st <= S_W3; end
      S_W3: begin {offs, bright} <= word; st <= S_PHASE; end
      S_PHASE: begin
        phase[item] <= sum_ph[9:0];
        ph <= sum_ph[9:2] + offs;
        sp <= spark[item];
        // mono patterns use the numbers of the matching RGB patterns
        pat <= mode[3:0];
        if (mono)
          case (mode[2:0])
            MP_ON[2:0]:      pat <= RP_SOLID[3:0];
            MP_BREATHE[2:0]: pat <= RP_BREATHE[3:0];
            MP_BLINK[2:0]:   pat <= RP_BLINK[3:0];
            MP_HEART[2:0]:   pat <= RP_HEART[3:0];
            MP_FLICKER[2:0]: pat <= RP_FIRE[3:0];
            default:         pat <= RP_OFF[3:0];
          endcase
        st <= S_SHAPE;
      end
      S_SHAPE: begin
        ramp <= ph[7] ? {~ph[6:0], 1'b1} : {ph[6:0], 1'b0};     // 0 .. 254 .. 1
        case (pat)
          RP_FIRE[3:0]:  sp <= sp - (sp >> 2) + {2'b00, rng[13:8]};               // a random value, smoothed
          RP_STORM[3:0]: sp <= rng[6:0] == 7'd0 ? 8'hFF : sp - (sp >> 2) - {7'b0, |sp};
          RP_SPARK[3:0]: sp <= rng[4:0] == 5'd0 ? 8'hFF : sp >> 1;
          default:       sp <= '0;
        endcase
        st <= S_WEIGHT;
      end
      S_WEIGHT: begin
        spark[item] <= sp;
        case (pat)
          RP_SOLID[3:0], RP_RAINBOW[3:0]: w <= 8'hFF;
          RP_BREATHE[3:0]: w <= ~ramp;
          RP_BLINK[3:0]:   w <= ph[7] ? 8'h00 : 8'hFF;
          RP_HEART[3:0]:                                                          // two pulses, then a rest
            if (ph < 8'd32)                         w <= ph[4] ? {~ph[3:0], 4'hF} : {ph[3:0], 4'h0};
            else if (ph >= 8'd48 && ph < 8'd80)     w <= ph[4] ? {1'b0, ph[3:0], 3'b0} : {1'b0, ~ph[3:0], 3'b0};
            else                                    w <= 8'h00;
          RP_CHASE[3:0]:   w <= ph[7:6] != 2'd0 ? 8'h00 : ph[5] ? {~ph[4:0], 3'b0} : {ph[4:0], 3'b0};
          default:         w <= sp;                                               // FIRE, STORM, SPARK
        endcase
        comp  <= '0;
        wait3 <= '0;
        st    <= S_MIX;
      end
      S_MIX:    if (wait3 == 2'd3) begin v <= mixed[7:0]; st <= S_BRIGHT; end
      S_BRIGHT: if (wait3 == 2'd3) begin v <= mp[15:8]; st <= S_GAMMA; end
      S_GAMMA:  if (wait3 == 2'd3) begin g <= mp[15:6]; st <= S_LIMIT; end
      S_LIMIT:  if (wait3 == 2'd3) st <= S_STORE;
      S_STORE: begin
        duty[{item[1:0], mono ? 2'd3 : comp}] <= mp[17:8];
        comp  <= comp + 1'b1;
        wait3 <= '0;
        st    <= S_MIX;
        if (mono || comp == 2'd2) begin
          item <= item + 1'b1;
          if (item == 3'd7) st <= S_IDLE;
          else              st <= S_W0;
        end
      end
      default: st <= S_IDLE;
    endcase
    if (rst) begin
      st <= S_IDLE;
      for (int i = 0; i < 8; i++) begin
        phase[i] <= '0;
        spark[i] <= '0;
      end
      for (int i = 0; i < 16; i++) duty[i] <= '0;
    end
  end

  // ------------------------------------------------------ 10-bit PWM, about 5 kHz
  localparam logic [6:0] PRESCALE = 7'(CLK_MHZ / 5 - 1);
  logic [6:0] pre;
  logic [9:0] pwm;
  always_ff @(posedge clk) begin
    pre <= pre == PRESCALE ? '0 : pre + 1'b1;
    if (pre == '0) pwm <= pwm + 1'b1;
    for (int i = 0; i < 4; i++) begin
      rgb_r[i] <= duty[i*4]     > pwm;
      rgb_g[i] <= duty[i*4 + 1] > pwm;
      rgb_b[i] <= duty[i*4 + 2] > pwm;
      led[i]   <= duty[i*4 + 3] > pwm;
    end
    if (rst) begin
      pre   <= '0;
      pwm   <= '0;
      led   <= '0;
      rgb_r <= '0;
      rgb_g <= '0;
      rgb_b <= '0;
    end
  end

  wire unused_led = &{1'b0, rng[31:14], rng[7], mixed[12:8], mp[21:18], mp[5:0], sum_ph[15:10]};
endmodule
`default_nettype wire
