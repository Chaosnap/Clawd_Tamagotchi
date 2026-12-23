// CLAWD.OS - board top level for the Digilent Arty A7-35T.
// Port names follow the official Arty-A7-35-Master.xdc.
module clawd_top #(
  parameter int CLK_MHZ     = 80,    // system clock, a multiple of 10 from 60 to 120
  parameter int CODE_K      = 20,
  parameter int GFX_K       = 14,
  parameter int WORLD_K     = 12,
  parameter int N_PART      = 512,
  parameter int N_LIFE      = 384,
  parameter int BAUD_DEF    = 6      // 2 Mbaud, see uart_phy
) (
  input  logic       CLK100MHZ,
  input  logic       ck_rst,         // RESET button, active low
  input  logic [3:0] btn,
  input  logic [3:0] sw,
  output logic [3:0] led,
  output logic       led0_r, led0_g, led0_b,
  output logic       led1_r, led1_g, led1_b,
  output logic       led2_r, led2_g, led2_b,
  output logic       led3_r, led3_g, led3_b,
  input  logic       uart_txd_in,    // PC -> FPGA
  output logic       uart_rxd_out,   // FPGA -> PC
  output logic       qspi_cs,
  inout  wire  [3:0] qspi_dq
);
  // ---------------------------------------------------------------- clock, reset
  logic clk, clk_mmcm, clk_fb, locked;

  // VCO = 100 MHz * M = 10 * CLK_MHZ (600..1200 MHz for speed grade -1)
  MMCME2_BASE #(
    .CLKIN1_PERIOD(10.0), .DIVCLK_DIVIDE(1), .CLKFBOUT_MULT_F(CLK_MHZ / 10.0), .CLKOUT0_DIVIDE_F(10.0)
  ) u_mmcm (
    .CLKIN1(CLK100MHZ), .CLKFBIN(clk_fb), .CLKFBOUT(clk_fb), .CLKOUT0(clk_mmcm), .LOCKED(locked),
    .PWRDWN(1'b0), .RST(1'b0),
    /* verilator lint_off PINCONNECTEMPTY */
    .CLKFBOUTB(), .CLKOUT0B(), .CLKOUT1(), .CLKOUT1B(), .CLKOUT2(), .CLKOUT2B(), .CLKOUT3(), .CLKOUT3B(),
    .CLKOUT4(), .CLKOUT5(), .CLKOUT6()
    /* verilator lint_on PINCONNECTEMPTY */
  );
  BUFG u_bufg (.I(clk_mmcm), .O(clk));

  // Until the clock is stable everything stands still; released synchronously
  logic rst;
  (* ASYNC_REG = "TRUE" *) logic [3:0] rst_sr;
  always_ff @(posedge clk or negedge locked) begin
    if (!locked) rst_sr <= 4'hF;
    else         rst_sr <= {rst_sr[2:0], 1'b0};
  end
  logic key_rst;
  reset_button u_key (.clk, .key_n(ck_rst), .rst(key_rst));
  always_ff @(posedge clk) rst <= rst_sr[3] || key_rst;

  // ---------------------------------------------- 1 kHz and 30 Hz time pulses
  logic [16:0] ms_cnt;
  logic [9:0]  tick_acc;             // 30 ticks per 1000 ms, without drift
  logic        ms, tick;
  always_ff @(posedge clk) begin
    ms   <= 1'b0;
    tick <= 1'b0;
    if (ms_cnt == 17'(CLK_MHZ * 1000 - 1)) begin
      ms_cnt <= '0;
      ms     <= 1'b1;
      if (tick_acc >= 10'd970) begin
        tick_acc <= tick_acc - 10'd970;
        tick     <= 1'b1;
      end else tick_acc <= tick_acc + 10'd30;
    end else ms_cnt <= ms_cnt + 1'b1;
    if (rst) begin
      ms_cnt   <= '0;
      tick_acc <= '0;
      ms       <= 1'b0;
      tick     <= 1'b0;
    end
  end

  // ----------------------------------------------------------------------- UART
  logic        rx_valid, tx_valid, tx_ready, tx_low;
  logic [7:0]  rx_data, tx_data;
  logic [15:0] baud;
  uart_phy #(.CLK_MHZ(CLK_MHZ), .BAUD_DEF(BAUD_DEF)) u_uart (
    .clk, .rst, .rxd(uart_txd_in), .txd(uart_rxd_out), .rx_valid, .rx_data, .tx_data, .tx_valid, .tx_ready, .tx_low, .baud);

  // -------------------------------------------------------------------- machine
  logic [3:0]  rgb_r, rgb_g, rgb_b;
  logic        spi_cs_n, spi_sck, spi_mosi, spi_miso;
  logic        core_idle, core_settled, dbg_valid;
  logic [4:0]  dbg_tid;
  logic [15:0] dbg_data;
  logic        unused_sim;
  assign unused_sim = &{1'b0, core_idle, core_settled, dbg_valid, dbg_tid, dbg_data};

  clawd_core #(
    .CLK_MHZ(CLK_MHZ), .CODE_K(CODE_K), .GFX_K(GFX_K), .WORLD_K(WORLD_K), .N_PART(N_PART), .N_LIFE(N_LIFE)
  ) u_core (
    .clk, .rst, .tick, .ms, .rx_valid, .rx_data, .tx_data, .tx_valid, .tx_ready, .tx_low, .baud,
    .btn, .sw, .led, .rgb_r, .rgb_g, .rgb_b,
    .spi_cs_n, .spi_sck, .spi_mosi, .spi_miso,
    .settled(core_settled), .idle(core_idle), .dbg_valid, .dbg_tid, .dbg_data);

  assign {led3_r, led2_r, led1_r, led0_r} = rgb_r;
  assign {led3_g, led2_g, led1_g, led0_g} = rgb_g;
  assign {led3_b, led2_b, led1_b, led0_b} = rgb_b;

  // ----------------------------------------------------------------- save flash
  // The configuration flash shares its clock pin with the FPGA's configuration
  // logic; user logic reaches it only through STARTUPE2.
  assign qspi_cs = spi_cs_n;
  /* verilator lint_off PINCONNECTEMPTY */
  IOBUF u_dq0 (.IO(qspi_dq[0]), .I(spi_mosi), .O(), .T(1'b0));
  IOBUF u_dq1 (.IO(qspi_dq[1]), .I(1'b0), .O(spi_miso), .T(1'b1));
  IOBUF u_dq2 (.IO(qspi_dq[2]), .I(1'b1), .O(), .T(1'b0));          // WP#
  IOBUF u_dq3 (.IO(qspi_dq[3]), .I(1'b1), .O(), .T(1'b0));          // HOLD#
  /* verilator lint_on PINCONNECTEMPTY */

  STARTUPE2 #(.PROG_USR("FALSE")) u_startup (
    /* verilator lint_off PINCONNECTEMPTY */
    .CFGCLK(), .CFGMCLK(), .EOS(), .PREQ(),
    /* verilator lint_on PINCONNECTEMPTY */
    .CLK(1'b0), .GSR(1'b0), .GTS(1'b0), .KEYCLEARB(1'b1), .PACK(1'b0),
    .USRCCLKO(spi_sck), .USRCCLKTS(1'b0), .USRDONEO(1'b1), .USRDONETS(1'b1));
endmodule
