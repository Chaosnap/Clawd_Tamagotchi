// The board around the chip, for sim/board.sh: its pins and nothing else.
`timescale 1ns / 1ps
module pins (
  input  logic        clk, ck_rst,
  input  logic [3:0]  btn, sw,
  output logic [3:0]  led,
  output logic [11:0] rgb,
  input  logic        rxd,             // towards the chip
  output logic        txd,
  output logic        spi_cs_n, spi_sck, spi_mosi,
  input  logic        spi_miso
);
  wire [3:0] dq;
  assign dq[1]    = spi_miso;
  assign spi_mosi = dq[0];
  assign spi_sck  = chip.u_startup.cclk;
  clawd_top chip (
    .CLK100MHZ(clk), .ck_rst, .btn, .sw, .led,
    .led0_r(rgb[0]), .led1_r(rgb[1]), .led2_r(rgb[2]),  .led3_r(rgb[3]),
    .led0_g(rgb[4]), .led1_g(rgb[5]), .led2_g(rgb[6]),  .led3_g(rgb[7]),
    .led0_b(rgb[8]), .led1_b(rgb[9]), .led2_b(rgb[10]), .led3_b(rgb[11]),
    .uart_txd_in(rxd), .uart_rxd_out(txd), .qspi_cs(spi_cs_n), .qspi_dq(dq));
endmodule
