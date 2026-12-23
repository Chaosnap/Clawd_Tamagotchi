// SPI flash engine for save games. HARDWARE.md section 17.
//
// It can only reach the last 512 KB of the flash: the upper five address bits are
// constants, so no register value can touch the bitstream. Erase and program need
// a two-word arm sequence and are single-shot.
module flash_ctrl
  import clawd_pkg::*;
  import regs_pkg::*;
(
  input  logic        clk,
  input  logic        rst,
  input  bus_t        bus,
  output logic [15:0] rdata,
  input  logic        ms,
  output logic        spi_cs_n,
  output logic        spi_sck,
  output logic        spi_mosi,
  input  logic        spi_miso
);
  localparam logic [4:0]  REGION     = 5'b11111;        // 0xF80000 .. 0xFFFFFF
  localparam logic [12:0] TIMEOUT_MS = 13'd5000;

  // ------------------------------------------------------------- registers, FBUF
  logic        reg_we, buf_hit;
  logic [10:0] page;
  logic [23:0] id;
  logic        busy, refused, armed, arm1;
  logic [6:0]  buf_raddr, buf_waddr;
  logic [15:0] buf_bus, buf_eng, eng_word;
  logic        eng_wr, eng_wr_ok;
  logic [6:0]  eng_waddr;
  logic [7:0]  nxt, next_byte;             // the byte to program after the one on the wire
  assign reg_we    = bus.we && bus.addr[15:5] == B_FLASH[15:5];
  assign buf_hit   = bus.addr[15:7] == B_FBUF[15:7];
  assign eng_wr_ok = eng_wr && !(bus.we && buf_hit);
  assign buf_waddr = eng_wr_ok ? eng_waddr : bus.addr[6:0];
  lutram #(.W(16), .D(128)) u_buf_a (.clk, .we((bus.we && buf_hit) || eng_wr_ok), .waddr(buf_waddr), .wdata(eng_wr_ok ? eng_word : bus.wdata), .raddr(buf_raddr), .rdata(buf_bus));
  lutram #(.W(16), .D(128)) u_buf_b (.clk, .we((bus.we && buf_hit) || eng_wr_ok), .waddr(buf_waddr), .wdata(eng_wr_ok ? eng_word : bus.wdata), .raddr(nxt[7:1]), .rdata(buf_eng));

  logic        r_reg1, r_buf1;
  logic [15:0] rd2;
  always_ff @(posedge clk) begin
    buf_raddr <= bus.addr[6:0];
    r_reg1    <= bus.re && bus.addr[15:5] == B_FLASH[15:5];
    r_buf1    <= bus.re && buf_hit;
    rd2       <= '0;
    if (r_buf1) rd2 <= buf_bus;
    if (r_reg1)
      case (buf_raddr[4:0])
        A_FPAGE[4:0]:  rd2 <= {5'b0, page};
        A_FSTAT[4:0]:  rd2 <= {13'b0, armed, refused, busy};
        A_FID_HI[4:0]: rd2 <= id[23:8];
        A_FID_LO[4:0]: rd2 <= {id[7:0], 8'h00};
        default:       rd2 <= '0;
      endcase
    rdata <= rd2;
    if (rst) begin
      r_reg1 <= 1'b0;
      r_buf1 <= 1'b0;
    end
  end

  // ------------------------------------------- SPI byte shifter, mode 0, clk / 8
  logic       b_go, b_run, b_done;
  logic [7:0] b_tx, b_sh;
  logic [5:0] b_cnt;                       // {bit[2:0], phase[2:0]}
  (* ASYNC_REG = "TRUE" *) logic [1:0] miso_s;
  always_ff @(posedge clk) begin
    miso_s <= {miso_s[0], spi_miso};
    b_done <= 1'b0;
    if (b_go) begin
      b_run    <= 1'b1;
      b_cnt    <= '0;
      b_sh     <= b_tx;
      spi_mosi <= b_tx[7];
    end else if (b_run) begin
      b_cnt <= b_cnt + 1'b1;
      if (b_cnt[2:0] == 3'd6) b_sh <= {b_sh[6:0], miso_s[1]};     // what the pin showed at the rising edge
      if (b_cnt[2:0] == 3'd7) spi_mosi <= b_sh[7];
      if (&b_cnt) begin
        b_run  <= 1'b0;
        b_done <= 1'b1;
      end
    end
    spi_sck <= b_run && b_cnt[2];
    if (rst) begin
      b_run    <= 1'b0;
      b_done   <= 1'b0;
      spi_sck  <= 1'b0;
      spi_mosi <= 1'b0;
    end
  end

  // ------------------------------------------------------------------- commands
  typedef enum logic [3:0] {S_BOOT, S_BOOT2, S_IDLE, S_OP, S_ADDR, S_DATA, S_POLL, S_CLOSE, S_GAP} state_t;
  state_t      st;
  logic [2:0]  cmd;                         // FCMD number being executed
  logic [1:0]  step;                        // 0 write enable, 1 the command, 2 poll
  logic [8:0]  cnt;
  logic [3:0]  gap;
  logic [12:0] ms_cnt;
  logic        writing, kick, last;
  assign writing = cmd == 3'd2 || cmd == 3'd3;
  assign nxt       = st == S_DATA ? cnt[7:0] + 1'b1 : 8'd0;
  assign next_byte = nxt[0] ? buf_eng[15:8] : buf_eng[7:0];
  assign last    = cmd == 3'd4 ? cnt == 9'd2 : cnt == 9'd255;

  function automatic logic [7:0] opcode(input logic [1:0] s, input logic [2:0] c);
    if (s == 2'd0)      opcode = 8'h06;
    else if (s == 2'd2) opcode = 8'h05;
    else
      case (c)
        3'd1:    opcode = 8'h03;
        3'd2:    opcode = 8'hD8;
        3'd3:    opcode = 8'h02;
        default: opcode = 8'h9F;
      endcase
  endfunction

  always_ff @(posedge clk) begin
    b_go <= 1'b0;
    kick <= 1'b0;
    if (eng_wr_ok) eng_wr <= 1'b0;
    if (ms) ms_cnt <= ms_cnt + 1'b1;

    case (st)
      // STARTUPE2 swallows the first clock pulses after configuration: send 16 while the flash is deselected.
      // Then wait until the flash is ready: the RESET button may have come in the middle of an erase, which goes on without us.
      S_BOOT: begin
        b_tx <= 8'hFF;
        b_go <= 1'b1;
        cnt  <= '0;
        gap  <= '0;
        st   <= S_BOOT2;
      end
      S_BOOT2: if (b_done) begin
        cnt <= cnt + 1'b1;
        step <= 2'd2;
        if (cnt == 9'd1) st <= S_GAP;
        else b_go <= 1'b1;
      end
      S_IDLE: if (kick) begin
        step <= writing ? 2'd0 : 2'd1;
        busy <= 1'b1;
        gap  <= '0;
        st   <= S_GAP;
      end else busy <= 1'b0;
      S_GAP: begin
        gap <= gap + 1'b1;
        if (gap == 4'd15) begin
          spi_cs_n <= 1'b0;
          b_tx     <= opcode(step, cmd);
          b_go     <= 1'b1;
          st       <= S_OP;
        end
      end
      S_OP: if (b_done) begin
        cnt  <= '0;
        b_tx <= 8'hFF;
        if (step == 2'd0) st <= S_CLOSE;
        else begin
          b_go <= 1'b1;
          if (step == 2'd2)      st <= S_POLL;
          else if (cmd == 3'd4)  st <= S_DATA;
          else begin
            b_tx <= {REGION, page[10:8]};
            st   <= S_ADDR;
          end
        end
      end
      S_ADDR: if (b_done) begin
        cnt  <= cnt + 1'b1;
        b_go <= 1'b1;
        b_tx <= cnt == 9'd0 && cmd != 3'd2 ? page[7:0] : 8'h00;    // an erase always names the start of the sector
        if (cnt == 9'd2) begin
          cnt  <= '0;
          b_tx <= next_byte;
          if (cmd == 3'd2) begin
            b_go <= 1'b0;
            st   <= S_CLOSE;
          end else st <= S_DATA;
        end
      end
      S_DATA: if (b_done) begin
        cnt <= cnt + 1'b1;
        if (cmd == 3'd4) id <= {id[15:0], b_sh};
        if (cmd == 3'd1) begin
          eng_word <= {b_sh, eng_word[15:8]};
          if (cnt[0]) begin
            eng_wr    <= 1'b1;
            eng_waddr <= cnt[7:1];
          end
        end
        b_tx <= next_byte;
        if (last) st <= S_CLOSE;
        else b_go <= 1'b1;
      end
      S_POLL: if (b_done) begin
        if (!b_sh[0]) st <= S_CLOSE;
        else if (ms_cnt >= TIMEOUT_MS) begin
          refused <= 1'b1;
          st      <= S_CLOSE;
        end else b_go <= 1'b1;
      end
      S_CLOSE: begin
        spi_cs_n <= 1'b1;
        gap      <= '0;
        ms_cnt   <= '0;
        step     <= step + 1'b1;
        if (step == 2'd0 || (step == 2'd1 && writing)) st <= S_GAP;
        else begin
          busy <= 1'b0;
          st   <= S_IDLE;
        end
      end
      default: st <= S_BOOT;
    endcase
    // register writes
    if (reg_we) begin
      case (bus.addr[4:0])
        A_FPAGE[4:0]: begin page <= bus.wdata[10:0]; arm1 <= 1'b0; armed <= 1'b0; end
        A_FARM[4:0]: begin
          arm1  <= bus.wdata == 16'hC1A0;
          armed <= arm1 && bus.wdata == 16'h5AFE;
        end
        A_FCMD[4:0]: begin
          arm1  <= 1'b0;
          armed <= 1'b0;
          if (busy || st != S_IDLE || kick || bus.wdata[2:0] == 3'd0 || bus.wdata > 16'd4
              || ((bus.wdata[2:0] == 3'd2 || bus.wdata[2:0] == 3'd3) && !armed)) refused <= 1'b1;
          else begin
            refused <= 1'b0;
            cmd     <= bus.wdata[2:0];
            kick    <= 1'b1;
            busy    <= 1'b1;
          end
        end
        default: begin arm1 <= 1'b0; armed <= 1'b0; end
      endcase
    end
    if (rst) begin
      st       <= S_BOOT;
      spi_cs_n <= 1'b1;
      busy     <= 1'b1;
      refused  <= 1'b0;
      armed    <= 1'b0;
      arm1     <= 1'b0;
      kick     <= 1'b0;
      b_go     <= 1'b0;
      eng_wr   <= 1'b0;
      page     <= '0;
      id       <= '0;
      cmd      <= '0;
      step     <= '0;
      ms_cnt   <= '0;
    end
  end
endmodule
