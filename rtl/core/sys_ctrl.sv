// The conductor: runs the phases of every tick, starts frames, and holds the
// SYS register block (time, terminal status, performance counters).
module sys_ctrl
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int CLK_MHZ = 80,
  parameter int N_PART  = 512,
  parameter int N_LIFE  = 384
) (
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        tick,          // 30 Hz pulse
  input  logic        ms,            // 1 kHz pulse
  // simulation phases
  output logic        ent_start,
  input  logic        ent_busy,
  output logic        cpu_tick,
  input  logic        cpu_idle,
  input  logic [31:0] cpu_live,
  output logic        eng_start,
  input  logic        part_busy,
  input  logic        life_busy,
  input  logic        ca_busy,
  input  logic        pal_busy,
  output logic        freeze,
  output logic [15:0] tick_cnt,      // simulation tick, low half
  // rendering
  output logic        comp_start,
  input  logic        comp_busy,
  output logic        scan_start,
  input  logic        scan_busy,
  output logic        direct,
  output logic        cmd_redraw,
  output logic        cmd_resync,
  output logic        cmd_detach,
  // terminal status
  input  logic        present,
  input  logic        connect,
  input  logic        kbd_ext,
  input  logic [8:0]  cols,
  input  logic [7:0]  rows,
  input  logic [15:0] baud,
  input  logic        tx_fire,       // one pulse per byte sent
  input  logic        frame_done,    // a frame with content was sent
  input  logic [13:0] dirty_cells,
  input  logic [31:0] rng,
  output logic        settled,       // the world has finished its tick (a frame may still be on its way)
  output logic        idle           // nothing at all left to do before the next tick
);
  // --------------------------------------------------------------- conductor
  typedef enum logic [2:0] {S_IDLE, S_ENT, S_RUN, S_COMP} state_t;
  state_t     state;
  logic [31:0] ticks;
  assign tick_cnt = ticks[15:0];
  logic       tick_pend, fresh, render_en, any_busy, scan_kick;
  logic [6:0] guard;                 // lets busy flags and thread wake-ups settle

  logic unused_rng;
  assign unused_rng = &{1'b0, rng[31:16]};

  assign any_busy = part_busy || life_busy || ca_busy || pal_busy;
  assign settled  = state == S_IDLE && !tick_pend;
  assign idle     = settled && !scan_busy && !scan_start && !scan_kick &&
                    !(fresh && present && render_en);

  always_ff @(posedge clk) begin
    ent_start  <= 1'b0;
    cpu_tick   <= 1'b0;
    eng_start  <= 1'b0;
    comp_start <= 1'b0;
    scan_start <= 1'b0;
    scan_kick  <= scan_start;        // scan_busy needs a clock to rise
    guard      <= (&guard) ? guard : guard + 1'b1;
    if (tick) tick_pend <= 1'b1;
    case (state)
      S_IDLE: begin
        guard <= '0;
        // A frame comes first even if the next tick is already due: it takes a millisecond,
        // and otherwise a thread that computes for many ticks would freeze the picture.
        if (fresh && present && render_en && !scan_busy && !scan_start && !scan_kick) begin
          fresh      <= 1'b0;
          comp_start <= 1'b1;
          state      <= S_COMP;
        end else if (tick_pend) begin
          tick_pend <= tick;
          ticks     <= ticks + 1'b1;
          ent_start <= 1'b1;
          state     <= S_ENT;
        end
      end
      S_ENT: if (guard >= 7'd4 && !ent_busy) begin
        cpu_tick  <= 1'b1;
        eng_start <= 1'b1;
        guard     <= '0;
        state     <= S_RUN;
      end
      // Threads that need longer than a tick keep running in the background.
      S_RUN: if (guard >= 7'd80 && !any_busy && (cpu_idle || tick_pend)) begin
        fresh <= 1'b1;
        state <= S_IDLE;
      end
      S_COMP: if (guard >= 7'd4 && !comp_busy) begin
        scan_start <= 1'b1;
        state      <= S_IDLE;
      end
      default: state <= S_IDLE;
    endcase
    if (rst) begin
      state     <= S_IDLE;
      tick_pend <= 1'b0;
      fresh     <= 1'b0;
      ticks     <= '0;
      guard     <= '0;
    end
  end

  // ----------------------------------------------------- performance counters
  logic [19:0] c_ent, c_cpu, c_part, c_life, c_ca, c_comp;
  logic [25:0] c_scan;
  logic [15:0] l_ent, l_cpu, l_part, l_life, l_ca, l_comp, l_scan;
  logic        cpu_run, scan_d;
  logic [15:0] frames, overrun, uptime, fps, txrate, dirty;
  logic [9:0]  ms_cnt;
  logic [5:0]  sec_cnt;
  logic [15:0] fps_cnt;
  logic [19:0] tx_cnt;
  logic        conn_flag, sec;

  function automatic logic [19:0] inc20(input logic [19:0] v);
    inc20 = (&v) ? v : v + 1'b1;
  endfunction

  assign sec = ms && ms_cnt == 10'd999;

  always_ff @(posedge clk) begin
    scan_d <= scan_busy;
    if (ent_start) begin
      l_part <= c_part[19:4];
      l_life <= c_life[19:4];
      l_ca   <= c_ca[19:4];
      l_cpu  <= c_cpu[19:4];
      c_ent  <= '0;
      c_cpu  <= '0;
      c_part <= '0;
      c_life <= '0;
      c_ca   <= '0;
    end else begin
      if (state == S_ENT) c_ent <= inc20(c_ent);
      if (cpu_run)        c_cpu <= inc20(c_cpu);
      if (part_busy)      c_part <= inc20(c_part);
      if (life_busy)      c_life <= inc20(c_life);
      if (ca_busy)        c_ca <= inc20(c_ca);
    end
    if (cpu_tick) l_ent <= c_ent[19:4];
    if (cpu_tick) cpu_run <= 1'b1;
    else if (state == S_RUN && guard >= 7'd80 && cpu_idle) cpu_run <= 1'b0;

    if (comp_start) c_comp <= '0;
    else if (comp_busy) c_comp <= inc20(c_comp);
    if (scan_start) begin
      l_comp <= c_comp[19:4];
      c_scan <= '0;
    end else if (scan_busy && !(&c_scan)) c_scan <= c_scan + 1'b1;
    if (scan_d && !scan_busy) begin
      l_scan <= c_scan[25:10];
      dirty  <= 16'(dirty_cells);
    end
    if (frame_done) frames <= frames + 1'b1;
    if (tick && (state != S_IDLE || tick_pend) && !(&overrun)) overrun <= overrun + 1'b1;

    if (ms) ms_cnt <= sec ? '0 : ms_cnt + 1'b1;
    if (sec) begin
      sec_cnt <= sec_cnt == 6'd59 ? '0 : sec_cnt + 1'b1;
      if (sec_cnt == 6'd59) uptime <= uptime + 1'b1;
      fps     <= fps_cnt;
      txrate  <= tx_cnt[19:4];
      fps_cnt <= 16'(frame_done);
      tx_cnt  <= 20'(tx_fire);
    end else begin
      fps_cnt <= fps_cnt + 16'(frame_done);
      if (tx_fire) tx_cnt <= inc20(tx_cnt);
    end
    if (rst) begin
      {c_ent, c_cpu, c_part, c_life, c_ca, c_comp} <= '0;
      {l_ent, l_cpu, l_part, l_life, l_ca, l_comp, l_scan} <= '0;
      {frames, overrun, uptime, fps, txrate, dirty} <= '0;
      c_scan  <= '0;
      ms_cnt  <= '0;
      sec_cnt <= '0;
      fps_cnt <= '0;
      tx_cnt  <= '0;
      cpu_run <= 1'b0;
      scan_d  <= 1'b0;
    end
  end

  // ------------------------------------------------------------ bus registers
  logic        wr;
  logic [2:0]  ctrl;
  logic [5:0]  live_n;
  logic        re1, re2;
  logic [5:0]  a1;
  logic [15:0] mux, q2;

  assign wr        = bus.we && bus.addr[15:6] == B_SYS[15:6];
  assign render_en = ctrl[0];
  assign freeze    = ctrl[1];
  assign direct    = ctrl[2];

  always_ff @(posedge clk) begin
    logic [5:0] n;
    n = '0;
    for (int i = 0; i < 32; i++) n = n + 6'(cpu_live[i]);
    live_n <= n;
  end

  always_ff @(posedge clk) begin
    cmd_redraw <= wr && bus.addr == A_SYS_CMD && bus.wdata[0];
    cmd_resync <= wr && bus.addr == A_SYS_CMD && bus.wdata[1];
    cmd_detach <= wr && bus.addr == A_SYS_CMD && bus.wdata[3];
    if (connect) conn_flag <= 1'b1;
    else if (wr && bus.addr == A_SYS_CMD && bus.wdata[2]) conn_flag <= 1'b0;
    if (wr && bus.addr == A_SYS_CTRL) ctrl <= bus.wdata[2:0];
    if (rst) begin
      ctrl      <= 3'b001;
      conn_flag <= 1'b0;
      cmd_redraw <= 1'b0;
      cmd_resync <= 1'b0;
      cmd_detach <= 1'b0;
    end
  end

  always_comb begin
    case ({B_SYS[15:6], a1})
      A_SYS_TICK:     mux = ticks[15:0];
      A_SYS_TICKHI:   mux = ticks[31:16];
      A_SYS_FRAME:    mux = frames;
      A_SYS_CTRL:     mux = 16'(ctrl);
      A_SYS_TERM:     mux = {13'h0, conn_flag, kbd_ext, present};
      A_SYS_TCOLS:    mux = 16'(cols);
      A_SYS_TROWS:    mux = 16'(rows);
      A_SYS_BAUD:     mux = baud;
      A_SYS_FPS:      mux = fps;
      A_SYS_TXRATE:   mux = txrate;
      A_SYS_DIRTY:    mux = dirty;
      A_SYS_CYC_ENT:  mux = l_ent;
      A_SYS_CYC_CPU:  mux = l_cpu;
      A_SYS_CYC_PART: mux = l_part;
      A_SYS_CYC_LIFE: mux = l_life;
      A_SYS_CYC_CA:   mux = l_ca;
      A_SYS_CYC_COMP: mux = l_comp;
      A_SYS_CYC_SCAN: mux = l_scan;
      A_SYS_THREADS:  mux = 16'(live_n);
      A_SYS_OVERRUN:  mux = overrun;
      A_SYS_VERSION:  mux = 16'h0100;
      A_SYS_CLKMHZ:   mux = 16'(CLK_MHZ);
      A_SYS_RNG:      mux = rng[15:0];
      A_SYS_CFG_ENT:  mux = 16'd64;
      A_SYS_CFG_PART: mux = 16'(N_PART);
      A_SYS_CFG_LIFE: mux = 16'(N_LIFE);
      A_SYS_THR_LO:   mux = cpu_live[15:0];
      A_SYS_THR_HI:   mux = cpu_live[31:16];
      A_SYS_UPTIME:   mux = uptime;
      default:        mux = 16'h0;
    endcase
  end

  always_ff @(posedge clk) begin
    re1   <= bus.re && bus.addr[15:6] == B_SYS[15:6] && !rst;
    a1    <= bus.addr[5:0];
    re2   <= re1;
    q2    <= mux;
    rdata <= re2 ? q2 : 16'h0;
  end
endmodule
