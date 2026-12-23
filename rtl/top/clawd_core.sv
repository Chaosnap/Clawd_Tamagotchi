// CLAWD.OS - the complete machine without board-specific parts.
module clawd_core
  import clawd_pkg::*;
#(
  parameter int CLK_MHZ     = 80,
  parameter int CODE_K  = 20,        // code memory, units of 1024 words
  parameter int GFX_K   = 14,        // graphics memory, units of 128 tiles
  parameter int WORLD_K = 12,        // tile RAM, units of 1024 map cells
  parameter int N_PART      = 512,
  parameter int N_LIFE      = 384
) (
  input  logic        clk,
  input  logic        rst,
  input  logic        tick,          // 30 Hz pulse
  input  logic        ms,            // 1 kHz pulse
  // terminal byte streams
  input  logic        rx_valid,
  input  logic [7:0]  rx_data,
  output logic [7:0]  tx_data,
  output logic        tx_valid,
  input  logic        tx_ready,
  input  logic        tx_low,        // the transmit buffer is nearly empty; 1 if there is none
  input  logic [15:0] baud,          // UART rate / 100, for display only
  // board
  input  logic [3:0]  btn,
  input  logic [3:0]  sw,
  output logic [3:0]  led,
  output logic [3:0]  rgb_r,
  output logic [3:0]  rgb_g,
  output logic [3:0]  rgb_b,
  // save flash
  output logic        spi_cs_n,
  output logic        spi_sck,
  output logic        spi_mosi,
  input  logic        spi_miso,
  // simulation
  output logic        settled,       // the world has finished its tick
  output logic        idle,          // ... and the frame has been sent: the next tick may come at once
  output logic        dbg_valid,
  output logic [4:0]  dbg_tid,
  output logic [15:0] dbg_data
);
  // ------------------------------------------------------------------ script bus
  bus_t        bus;
  logic [15:0] bus_rdata;
  logic [15:0] rd_ent, rd_sys, rd_world, rd_eeng, rd_part, rd_life, rd_ca, rd_path,
               rd_comp, rd_pal, rd_term, rd_inp, rd_led, rd_flash;

  always_ff @(posedge clk)
    bus_rdata <= rd_ent | rd_sys | rd_world | rd_eeng | rd_part | rd_life | rd_ca | rd_path |
                 rd_comp | rd_pal | rd_term | rd_inp | rd_led | rd_flash;

  // --------------------------------------------------------------------- random
  logic [31:0] rng;
  logic        stir;
  (* ASYNC_REG = "TRUE" *) logic [1:0] btn_any;     // synchroniser
  always_ff @(posedge clk) begin
    btn_any <= {btn_any[0], |btn};
    stir    <= rx_valid || (btn_any[1] && ms);
  end
  rng32 u_rng (.clk, .rst, .stir, .q(rng));

  // ------------------------------------------------------------------ conductor
  logic        ent_start, ent_busy, cpu_tick, cpu_idle, eng_start, freeze;
  logic        part_busy, life_busy, ca_busy, pal_busy;
  logic        comp_start, comp_busy, scan_start, scan_busy, direct;
  logic        cmd_redraw, cmd_resync, cmd_detach;
  logic        present, connect, detach, heartbeat, kbd_ext, frame_done;
  logic [31:0] cpu_live;
  logic [15:0] tick_cnt;
  logic [8:0]  cols;
  logic [7:0]  rows;
  logic [13:0] dirty_cells;

  sys_ctrl #(.CLK_MHZ(CLK_MHZ), .N_PART(N_PART), .N_LIFE(N_LIFE)) u_sys (
    .clk, .rst, .bus, .rdata(rd_sys), .tick, .ms,
    .ent_start, .ent_busy, .cpu_tick, .cpu_idle, .cpu_live, .eng_start,
    .part_busy, .life_busy, .ca_busy, .pal_busy, .freeze, .tick_cnt,
    .comp_start, .comp_busy, .scan_start, .scan_busy, .direct, .cmd_redraw, .cmd_resync, .cmd_detach,
    .present, .connect, .kbd_ext, .cols, .rows, .baud, .tx_fire(tx_valid && tx_ready),
    .frame_done, .dirty_cells, .rng, .settled, .idle);

  logic [11:0] x_addr;               // constants in the spare bits of the picture memory
  logic [15:0] x_data;
  claw_core #(.CODE_K(CODE_K)) u_cpu (
    .clk, .rst, .tick(cpu_tick), .idle(cpu_idle), .live(cpu_live), .rng,
    .bus, .bus_rdata, .x_addr, .x_data, .dbg_valid, .dbg_tid, .dbg_data);

  // ------------------------------------------------------------- shared memories
  logic [9:0]  ee_addr, ce_addr;
  logic        ee_we;
  logic [15:0] ee_wdata, ent_rdata;

  entity_ram u_ent_ram (
    .clk, .rst, .bus, .rdata(rd_ent),
    .b_addr(ent_busy ? ee_addr : ce_addr), .b_we(ent_busy && ee_we), .b_wdata(ee_wdata), .b_rdata(ent_rdata));

  logic     [NCLI-1:0]       wm_req, wm_gnt, wm_rvalid;
  logic     [NCLI-1:0][13:0] wm_addr;
  logic     [NCLI-1:0][3:0]  mt_id;
  mapdesc_t [NCLI-1:0]       mt;
  logic     [15:0]           wm_rd;

  world_mem #(.WORLD_K(WORLD_K)) u_world (
    .clk, .rst, .bus, .rdata(rd_world), .req(wm_req), .addr(wm_addr), .gnt(wm_gnt), .rvalid(wm_rvalid), .rd(wm_rd), .mt_id, .mt);

  // ------------------------------------------------------------------- engines
  view_t view;
  logic  part_draw, part_dbusy, life_draw, life_dbusy, ca_draw, ca_dbusy;
  plot_t part_plot, life_plot, ca_plot;

  entity_engine u_ent (
    .clk, .rst, .bus, .rdata(rd_eeng), .start(ent_start), .freeze, .busy(ent_busy),
    .ent_addr(ee_addr), .ent_we(ee_we), .ent_wdata(ee_wdata), .ent_rdata,
    .wm_req(wm_req[CLI_ENT]), .wm_addr(wm_addr[CLI_ENT]), .wm_gnt(wm_gnt[CLI_ENT]), .wm_rvalid(wm_rvalid[CLI_ENT]), .wm_rd,
    .mt_id(mt_id[CLI_ENT]), .mt(mt[CLI_ENT]));

  particle_engine #(.N_PART(N_PART)) u_part (
    .clk, .rst, .bus, .rdata(rd_part), .start(eng_start), .freeze, .busy(part_busy), .view, .rng,
    .wm_req(wm_req[CLI_PART]), .wm_addr(wm_addr[CLI_PART]), .wm_gnt(wm_gnt[CLI_PART]), .wm_rvalid(wm_rvalid[CLI_PART]), .wm_rd,
    .mt_id(mt_id[CLI_PART]), .mt(mt[CLI_PART]),
    .draw(part_draw), .draw_busy(part_dbusy), .plot(part_plot));

  life_engine #(.N_LIFE(N_LIFE)) u_life (
    .clk, .rst, .bus, .rdata(rd_life), .start(eng_start), .freeze, .busy(life_busy), .view, .tick_cnt, .rng,
    .draw(life_draw), .draw_busy(life_dbusy), .plot(life_plot));

  ca_engine u_ca (
    .clk, .rst, .bus, .rdata(rd_ca), .start(eng_start), .freeze, .busy(ca_busy), .tick_cnt, .rng,
    .draw(ca_draw), .draw_busy(ca_dbusy), .plot(ca_plot));

  path_engine u_path (
    .clk, .rst, .bus, .rdata(rd_path),
    .wm_req(wm_req[CLI_PATH]), .wm_addr(wm_addr[CLI_PATH]), .wm_gnt(wm_gnt[CLI_PATH]), .wm_rvalid(wm_rvalid[CLI_PATH]), .wm_rd,
    .mt_id(mt_id[CLI_PATH]), .mt(mt[CLI_PATH]));

  // --------------------------------------------------------------------- video
  logic        [12:0] bb_addr;
  logic        [15:0] bb_data;
  logic signed [8:0]  scroll_dx;
  logic signed [6:0]  scroll_dy;
  logic        [7:0]  pal_addr;
  logic        [23:0] pal_rgb;
  logic               pal_dirty, pal_diff, pal_ack;

  compositor #(.GFX_K(GFX_K)) u_comp (
    .clk, .rst, .bus, .rdata(rd_comp), .start(comp_start), .busy(comp_busy), .tick_cnt, .rng, .view,
    .wm_req(wm_req[CLI_COMP]), .wm_addr(wm_addr[CLI_COMP]), .wm_gnt(wm_gnt[CLI_COMP]), .wm_rvalid(wm_rvalid[CLI_COMP]), .wm_rd,
    .mt_id(mt_id[CLI_COMP]), .mt(mt[CLI_COMP]),
    .ent_addr(ce_addr), .ent_rdata,
    .ca_draw, .ca_busy(ca_dbusy), .ca_plot, .life_draw, .life_busy(life_dbusy), .life_plot, .part_draw, .part_busy(part_dbusy), .part_plot,
    .bb_addr, .bb_data, .scroll_dx, .scroll_dy, .x_addr, .x_data);

  palette_engine u_pal (
    .clk, .rst, .bus, .rdata(rd_pal), .start(eng_start), .busy(pal_busy),
    .pal_addr, .pal_rgb, .pal_dirty, .pal_diff, .pal_ack);

  term_engine u_term (
    .clk, .rst, .bus, .rdata(rd_term), .start(scan_start), .busy(scan_busy), .scroll_dx, .scroll_dy,
    .redraw(cmd_redraw), .resync(connect || cmd_resync), .detach, .heartbeat, .present, .direct, .cols, .rows,
    .bb_addr, .bb_data, .pal_addr, .pal_rgb, .pal_dirty, .pal_diff, .pal_ack,
    .tx_data, .tx_valid, .tx_ready, .tx_low, .dirty_cells, .frame_done);

  // --------------------------------------------------------- input, lights, save
  key_t   key;
  mouse_t mouse;

  term_input u_tin (
    .clk, .rst, .ms, .rx_valid, .rx_data, .cmd_detach, .key, .mouse, .present, .connect, .detach, .heartbeat, .kbd_ext, .cols, .rows);

  input_ctrl u_inp (
    .clk, .rst, .bus, .rdata(rd_inp), .tick(cpu_tick), .ms, .btn_raw(btn), .sw_raw(sw), .key, .mouse, .kbd_ext, .present);

  led_engine #(.CLK_MHZ(CLK_MHZ)) u_led (
    .clk, .rst, .bus, .rdata(rd_led), .tick, .rng, .led, .rgb_r, .rgb_g, .rgb_b);

  flash_ctrl u_flash (
    .clk, .rst, .bus, .rdata(rd_flash), .ms, .spi_cs_n, .spi_sck, .spi_mosi, .spi_miso);
endmodule
