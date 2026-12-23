// Tile RAM of the whole world and the map descriptor table.
// Port A belongs to the script bus, port B is shared by NCLI readers with
// fixed priority (lower index first). Data return 3 clocks after the grant.
`default_nettype none
module world_mem
  import clawd_pkg::*;
  import regs_pkg::*;
#(
  parameter int WORLD_K = 12          // tile RAM in units of 1024 cells
) (
  input  logic                       clk,
  input  logic                       rst,
  input  bus_t                       bus,
  output logic [15:0]                rdata,
  input  logic     [NCLI-1:0]        req,
  input  logic     [NCLI-1:0][13:0]  addr,
  output logic     [NCLI-1:0]        gnt,
  output logic     [NCLI-1:0]        rvalid,
  output logic     [15:0]            rd,
  input  logic     [NCLI-1:0][3:0]   mt_id,
  output mapdesc_t [NCLI-1:0]        mt
);
  // --- tile RAM -----------------------------------------------------------
  logic            w_hit;
  logic            w_re1, w_re2;
  logic [15:0]     w_q;
  logic [13:0]     b_addr;
  logic [NCLI-1:0] v1, v2;

  assign w_hit = bus.addr[15:14] == B_WORLD[15:14];

  always_comb begin
    logic taken;
    taken  = 1'b0;
    gnt    = '0;
    b_addr = addr[0];
    for (int i = 0; i < NCLI; i++) begin
      if (req[i] && !taken) begin
        gnt[i] = 1'b1;
        b_addr = addr[i];
        taken  = 1'b1;
      end
    end
  end

  ram_banked #(.W(16), .KWORDS(WORLD_K), .AW(14), .INIT("world")) u_ram (
    .clk, .a_we(bus.we && w_hit), .a_addr(bus.addr[13:0]), .a_wdata(bus.wdata), .a_rdata(w_q),
    .b_addr, .b_rdata(rd));

  always_ff @(posedge clk) begin
    if (rst) begin
      v1     <= '0;
      v2     <= '0;
      rvalid <= '0;
    end else begin
      v1     <= gnt;
      v2     <= v1;
      rvalid <= v2;
    end
  end

  // --- map table: one LUT RAM copy per reader, one for the bus --------------
  logic        m_hit, m_we;
  logic [15:0] m_base_q, m_dim_q;
  logic        m_re1, m_re2, m_f1;
  logic [3:0]  m_id1;
  logic [15:0] m_q2;

  assign m_hit = bus.addr[15:5] == B_MAPTAB[15:5];
  assign m_we  = bus.we && m_hit;

  generate
    for (genvar g = 0; g < NCLI; g++) begin : g_mt
      logic [13:0] base;
      logic [15:0] dim;
      lutram #(.W(14), .D(16)) u_base (.clk, .we(m_we && !bus.addr[0]), .waddr(bus.addr[4:1]), .wdata(bus.wdata[13:0]),
                                       .raddr(mt_id[g]), .rdata(base));
      lutram #(.W(16), .D(16)) u_dim  (.clk, .we(m_we && bus.addr[0]), .waddr(bus.addr[4:1]), .wdata(bus.wdata),
                                       .raddr(mt_id[g]), .rdata(dim));
      assign mt[g] = {base, dim};      // mapdesc_t: base, wrap, h, w
    end
  endgenerate

  lutram #(.W(16), .D(16)) u_bus_base (.clk, .we(m_we && !bus.addr[0]), .waddr(bus.addr[4:1]), .wdata(bus.wdata),
                                       .raddr(m_id1), .rdata(m_base_q));
  lutram #(.W(16), .D(16)) u_bus_dim  (.clk, .we(m_we && bus.addr[0]), .waddr(bus.addr[4:1]), .wdata(bus.wdata),
                                       .raddr(m_id1), .rdata(m_dim_q));

  always_ff @(posedge clk) begin
    m_id1 <= bus.addr[4:1];
    m_f1  <= bus.addr[0];
    m_re1 <= bus.re && m_hit && !rst;
    m_re2 <= m_re1;
    m_q2  <= m_f1 ? m_dim_q : m_base_q;
  end

  // --- bus read: tile data arrive after 3 clocks, map table is delayed to match
  logic        w_re3;
  logic [15:0] m_q3;
  always_ff @(posedge clk) begin
    w_re1 <= bus.re && w_hit && !rst;
    w_re2 <= w_re1;
    w_re3 <= w_re2;
    m_q3  <= m_re2 ? m_q2 : 16'h0;
  end
  assign rdata = (w_re3 ? w_q : 16'h0) | m_q3;
endmodule
`default_nettype wire
