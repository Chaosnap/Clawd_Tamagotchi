// HASH and NOISE of claw_core: seven multipliers, one result per clock, latency 17.
// tools/isa.py (hash16, noise8) is the reference; the results match bit for bit.
//
// NOISE needs four lattice values k -> ((k ^ k<<5) * 0x9E3B) folded to 8 bits. HASH needs two
// chained multiplications. Corner (1,0) runs three clocks behind corner (0,0), so that HASH
// can use the first multiplier and then the second one.
`default_nettype none
module claw_core_noise
  import isa_pkg::*;
(
  input  logic        clk,
  input  logic        is_hash,
  input  logic [15:0] x,
  input  logic [15:0] y,
  output logic [15:0] hash,     // 17 clocks after x and y
  output logic [7:0]  noise
);
  function automatic logic [15:0] spread(input logic [15:0] k);
    spread = k ^ {k[10:0], 5'b0};
  endfunction

  // clocks 1..4: lattice coordinates k = xi + 57 * yi
  logic [11:0] xi1, xj1, yi1, yj1, xi2, xj2, yi2, yj2, xi3, xj3;
  logic [15:0] row2, rowj2, row3, rowj3, k00, k10, k01, k11, h1, h2, h3, h4;
  logic [4:0]  fx [1:12];
  logic [4:0]  fy [1:15];
  logic [6:0]  hs;                                    // is_hash, delayed
  always_ff @(posedge clk) begin
    hs    <= {hs[5:0], is_hash};
    xi1   <= x[15:4];
    xj1   <= x[15:4] + 12'd1;
    yi1   <= y[15:4];
    yj1   <= y[15:4] + 12'd1;
    fx[1] <= noise_fade(x[3:0]);
    fy[1] <= noise_fade(y[3:0]);
    for (int i = 2; i <= 12; i++) fx[i] <= fx[i-1];
    for (int i = 2; i <= 15; i++) fy[i] <= fy[i-1];
    h1    <= (x ^ {y[8:0], y[15:9]}) + 16'h9E37;
    row2  <= {yi1[9:0], 6'b0} - {1'b0, yi1, 3'b0};    // 56 * yi
    rowj2 <= {yj1[9:0], 6'b0} - {1'b0, yj1, 3'b0};
    {xi2, xj2, yi2, yj2} <= {xi1, xj1, yi1, yj1};
    h2    <= h1 ^ (h1 >> 5);
    row3  <= row2 + {4'b0, yi2};
    rowj3 <= rowj2 + {4'b0, yj2};
    {xi3, xj3} <= {xi2, xj2};
    h3    <= h2;
    k00   <= row3 + {4'b0, xi3};
    k10   <= row3 + {4'b0, xj3};
    k01   <= rowj3 + {4'b0, xi3};
    k11   <= rowj3 + {4'b0, xj3};
    h4    <= h3;
  end

  // clocks 5..7 (first, third, fourth multiplier) and 8..10 (second one)
  logic [15:0] a0, a1, a2, a3, b0, b1, m0, m1, m2, m3, p0, p1, p2, p3, d5, d6, d7;
  logic [15:0] q0 [1:3];
  logic [15:0] q2 [1:3];
  logic [15:0] q3 [1:3];
  always_ff @(posedge clk) begin
    a0 <= hs[3] ? h4 : spread(k00);
    b0 <= hs[3] ? 16'h6B43 : 16'h9E3B;
    a2 <= spread(k01);
    a3 <= spread(k11);
    d5 <= spread(k10);
    d6 <= d5;
    d7 <= d6;
    m0 <= a0 * b0;
    m2 <= a2 * 16'h9E3B;
    m3 <= a3 * 16'h9E3B;
    p0 <= m0;
    p2 <= m2;
    p3 <= m3;
    a1 <= hs[6] ? p0 ^ (p0 >> 7) : d7;
    b1 <= hs[6] ? 16'h4D2D : 16'h9E3B;
    m1 <= a1 * b1;
    p1 <= m1;
    q0[1] <= p0;
    q2[1] <= p2;
    q3[1] <= p3;
    for (int i = 2; i <= 3; i++) begin
      q0[i] <= q0[i-1];
      q2[i] <= q2[i-1];
      q3[i] <= q3[i-1];
    end
  end

  // clock 11: the four lattice values; 12..17: two interpolations along x, one along y
  logic [7:0]         v00, v10, v01, v11, v00b, v01b, v00c, v01c;
  logic signed [8:0]  dt, db;
  logic [4:0]         fx12, fy15;
  logic signed [14:0] mt, mb;
  logic [11:0]        top, bot, topb, topc;
  logic signed [12:0] dv;
  logic signed [18:0] mv;
  logic [15:0]        hd [11:16];
  assign fx12 = fx[12];
  assign fy15 = fy[15];
  always_ff @(posedge clk) begin
    v00 <= q0[3][15:8] ^ q0[3][7:0];
    v01 <= q2[3][15:8] ^ q2[3][7:0];
    v11 <= q3[3][15:8] ^ q3[3][7:0];
    v10 <= p1[15:8] ^ p1[7:0];
    dt  <= $signed({1'b0, v10}) - $signed({1'b0, v00});
    db  <= $signed({1'b0, v11}) - $signed({1'b0, v01});
    {v00b, v01b} <= {v00, v01};
    mt  <= dt * $signed({1'b0, fx12});
    mb  <= db * $signed({1'b0, fx12});
    {v00c, v01c} <= {v00b, v01b};
    top <= 12'(mt + $signed({3'b0, v00c, 4'b0}));
    bot <= 12'(mb + $signed({3'b0, v01c, 4'b0}));
    dv  <= $signed({1'b0, bot}) - $signed({1'b0, top});
    topb <= top;
    mv  <= dv * $signed({1'b0, fy15});
    topc <= topb;
    noise <= 8'((mv + $signed({3'b0, topc, 4'b0})) >>> 8);
    hd[11] <= p1 ^ (p1 >> 8);
    for (int i = 12; i <= 16; i++) hd[i] <= hd[i-1];
    hash <= hd[16];
  end
endmodule
`default_nettype wire
