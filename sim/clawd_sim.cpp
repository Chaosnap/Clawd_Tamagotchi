// Plays CLAWD.OS without a board: the real RTL plus time, buttons, flash and a strict terminal.
// Commands and purpose: docs/spec/SIMULATION.md. Nothing here knows the rules of the game.
#ifdef BOARD                                     // the whole board from the outside, RTL or Vivado's netlist: sim/board.sh
#include "Vpins.h"
typedef Vpins Chip;
#else
#include "Vclawd_core.h"
#include "Vclawd_core___024root.h"
typedef Vclawd_core Chip;
#endif
#include "verilated.h"
#if VM_TRACE
#include "verilated_fst_c.h"
#endif
#include <algorithm>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

using std::string; using std::vector;
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64;

static VerilatedContext* ctx;
static Chip* top;
#define R top->rootp
#if VM_TRACE
static VerilatedFstC* wave;
#endif
static u64 cycles = 0;
static int errors = 0;
static string where = "start";
static void complain(const char* f, ...) {
  va_list a; va_start(a, f); printf("ERROR (%s): ", where.c_str()); vprintf(f, a); printf("\n"); va_end(a); fflush(stdout);
  if (++errors > 40) { printf("too many errors\n"); exit(1); }
}

// ---------------------------------------------------------------- flash, 16 MB, only the save region is kept
struct Flash {
  static const u32 BASE = 0xF80000;
  vector<u8> mem = vector<u8>(0x80000, 0xFF);
  int swallowed = 0, nbit = 0; bool sck = false, cs = true, wel = false; u64 wip = 0;
  u8 sh = 0, cmd = 0, q = 0xFF; u32 a = 0; vector<u8> page; int programs = 0, erases = 0;
  void pins(bool cs_n, bool ck, bool mosi) {
    if (cs && !cs_n) { nbit = 0; cmd = 0; a = 0; page.clear(); }
    if (ck && !sck) {
      if (swallowed < 3) swallowed++;                                    // STARTUPE2 eats the first pulses
      else if (!cs_n) rise(mosi);
    }
    if (!ck && sck && !cs_n && swallowed >= 3) fall();
    if (!cs && cs_n) stop();
    cs = cs_n; sck = ck;
  }
  void rise(bool d) {
    sh = sh << 1 | d; nbit++;
    if (nbit % 8) return;
    if (nbit == 8) {
      cmd = sh;
      if (wip > cycles && cmd != 5) complain("flash: command %02x while busy", cmd);
      if (!strchr("\x9F\x03\x06\x02\xD8\x05", cmd) || !cmd) complain("flash: unknown command %02x", cmd);
    } else if (nbit <= 32) a = (a << 8 | sh) & 0xFFFFFF;
    else if (cmd == 2) page.push_back(sh);
  }
  void fall() {
    if (nbit >= 8 && nbit % 8 == 0) {
      q = 0xFF;
      if (cmd == 0x9F) q = nbit == 8 ? 0x20 : nbit == 16 ? 0xBA : 0x18;
      if (cmd == 5) q = (wip > cycles) | wel << 1;
      if (cmd == 3 && nbit >= 32) { if (a < BASE) complain("flash: read below the save region"); q = mem[(a + (nbit - 32) / 8) & 0x7FFFF]; }
    }
    top->spi_miso = q >> (7 - nbit % 8) & 1;
  }
  void stop() {
    if (cmd == 6) wel = true;
    if (cmd == 2 || cmd == 0xD8) {
      if (!wel) complain("flash: write without write enable");
      else if (a < BASE) complain("flash: write to %06x, outside the save region", a);
      else if (cmd == 2) { for (size_t i = 0; i < page.size(); i++) mem[(a & 0x7FF00) | ((a + i) & 255)] &= page[i]; programs++; wip = cycles + 3000; }
      else { std::fill_n(mem.begin() + (a & 0x70000), 0x10000, 0xFF); erases++; wip = cycles + 20000; }
      wel = false;
    }
  }
} flash;

// ---------------------------------------------------------------- terminal, the part of kitty that is used
struct Term {
  struct Cell { u32 ch = ' '; int w = 1; int fg = -1, bg = -1; };          // colour: -1 default, 0..255 palette, 1<<24 | rgb
  int cols = 160, rows = 50; bool there = false, kitty = true;
  vector<vector<Cell>> main_, alt, *g = &main_; bool torn = false;         // RESET has come in the middle of a sequence
  int x = 0, y = 0, top_ = 0, bottom = 49, fg = -1, bg = -1, last = 0, lastw = 1, keyboard = 0;
  std::map<int, bool> modes; std::map<int, u32> pal; string title, buf;
  u64 bytes = 0, frames = 0, framebytes = 0, framestart = 0; vector<u32> sizes;
  std::deque<u8>* reply = nullptr;

  void size(int c, int r) { cols = c; rows = r; main_.assign(r, vector<Cell>(c)); alt = main_; top_ = 0; bottom = r - 1; x = y = 0; }
  void say(const string& s) { for (char c : s) reply->push_back(c); }
  void cut(vector<Cell>& r, int c) {
    if (c < 0 || c >= cols) return;
    if (r[c].w == 2 && c + 1 < cols) r[c + 1] = {' ', 1, r[c].fg, r[c].bg};
    if (r[c].w == 0 && c > 0) r[c - 1] = {' ', 1, r[c - 1].fg, r[c - 1].bg};
  }
  void put(u32 ch, int w) {
    if (x + w > cols) { if (modes.count(7) && modes[7]) complain("terminal: wrapped at the right edge"); x = cols - w; }
    auto& r = (*g)[y];
    for (int k = 0; k < w; k++) cut(r, x + k);
    r[x] = {ch, w, fg, bg};
    if (w == 2) r[x + 1] = {0, 0, fg, bg};
    x += w; last = ch; lastw = w;
  }
  void scroll(int n) {
    for (int i = 0; i < std::min(abs(n), rows); i++) {
      int a = n > 0 ? top_ : bottom, b = n > 0 ? bottom : top_;
      g->erase(g->begin() + a); g->insert(g->begin() + b, vector<Cell>(cols));
    }
  }
  void feed(u8 b) {
    bytes++; framebytes++; buf.push_back(b);
    size_t n = buf.size(); u8 c = buf[0];
    if (c == 0x1B) {
      if (n < 2) return;
      if (buf[1] == '\\') { torn = false; buf.clear(); return; }
      if (torn && b == 0x1B && buf[1] != ']') { buf = "\x1b"; return; }                            // a new sequence ends one that was cut off
      if (buf[1] == '[') { if (n > 2 && b >= 0x40) { csi(buf.substr(2, n - 3), b); buf.clear(); } else if (n > 60) bad("CSI too long"); }
      else if (buf[1] == ']') { if (n > 3 && b == '\\' && buf[n - 2] == 0x1B) { if (torn) torn = false; else osc(buf.substr(2, n - 4)); buf.clear(); } else if (n > 8000) bad("OSC too long"); }
      else bad("unknown escape");
      return;
    }
    if (c == 8) { x = std::max(0, std::min(x, cols) - 1); buf.clear(); return; }
    if (c < 32 || c == 127) { bad("control code"); return; }
    size_t need = c < 0x80 ? 1 : c < 0xE0 ? 2 : c < 0xF0 ? 3 : 4;
    if (n < need) return;
    u32 cp = need == 1 ? c : c & (0xFF >> (need + 1));
    for (size_t i = 1; i < need; i++) { if ((buf[i] & 0xC0) != 0x80) { bad("UTF-8"); return; } cp = cp << 6 | (buf[i] & 63); }
    buf.clear();
    put(cp, cp >= 0x2E80 && cp < 0xFFE8 ? 2 : 1);
  }
  void restart() { torn = !buf.empty() && buf[0] == 0x1B; if (!torn) buf.clear(); modes[2026] = false; }         // RESET: whatever was on its way ends here
  void bad(const char* why) {
    string s; for (u8 c : buf) { char t[8]; snprintf(t, 8, c > 32 && c < 127 ? "%c" : "<%02x>", c); s += t; }
    complain("terminal: %s: %s", why, s.c_str()); buf.clear();
  }
  void osc(const string& t) {
    vector<string> p; std::stringstream ss(t); string s; while (std::getline(ss, s, ';')) p.push_back(s);
    if (p[0] == "4" && p.size() % 2 == 1 && p.size() > 1) {
      for (size_t k = 1; k < p.size(); k += 2) {
        int n = atoi(p[k].c_str()); if (n < 0 || n > 255 || p[k + 1].size() != 7 || p[k + 1][0] != '#') { bad("palette"); return; }
        pal[n] = strtoul(p[k + 1].c_str() + 1, 0, 16);
      }
    } else if (p[0] == "104") pal.clear();
    else if (p[0] == "2") title = p[1];
    else bad("OSC");
  }
  void csi(const string& p, char f) {
    if (p[0] == '?' && (f == 'h' || f == 'l')) {
      int m = atoi(p.c_str() + 1); bool on = f == 'h';
      if (m == 2026) {
        if (modes[2026] == on) complain("terminal: frame brackets do not match");
        if (on) framestart = bytes; else { frames++; sizes.push_back(bytes - framestart); }
      }
      if (m == 1049) { if (on) { alt.assign(rows, vector<Cell>(cols)); g = &alt; } else { g = &main_; keyboard = 0; } }
      modes[m] = on; return;
    }
    if (p[0] == '=' && f == 'u') { keyboard = atoi(p.c_str() + 1); return; }
    if (p == "?" && f == 'u') { if (kitty) say("\x1b[?11u"); return; }
    vector<int> a; std::stringstream ss(p); string s; while (std::getline(ss, s, ';')) a.push_back(atoi(s.c_str()));
    if (a.empty()) a.push_back(0);
    int n = std::max(1, a[0]); auto& r = (*g)[y];
    switch (f) {
      case 'H': y = std::min(n, rows) - 1; x = std::min(std::max(1, a.size() > 1 ? a[1] : 1), cols) - 1;
                if (n > rows || (a.size() > 1 && a[1] > cols)) complain("terminal: cursor outside, %d;%d", n, a.size() > 1 ? a[1] : 1);
                break;
      case 'G': x = std::min(n, cols) - 1; break;
      case 'C': x = std::min(std::min(x, cols - 1) + n, cols - 1); break;
      case 'B': x = std::min(x, cols - 1); y = std::min(y + n, y <= bottom ? bottom : rows - 1); break;
      case 'P':
        x = std::min(x, cols - 1); n = std::min(n, cols - x);
        if (r[x].w == 0) cut(r, x);
        if (x + n < cols && r[x + n].w == 0) r[x + n] = {' ', 1, -1, r[x + n].bg};
        r.erase(r.begin() + x, r.begin() + x + n);
        for (int i = 0; i < n; i++) r.push_back({' ', 1, -1, bg});
        break;
      case '@':
        x = std::min(x, cols - 1); n = std::min(n, cols - x);
        if (r[x].w == 0) { cut(r, x); r[x] = {' ', 1, -1, r[x].bg}; }
        r.insert(r.begin() + x, n, Cell{' ', 1, -1, bg}); r.resize(cols);
        if (r.back().w == 2) r.back() = {' ', 1, -1, r.back().bg};
        break;
      case 'S': scroll(n); break;
      case 'T': scroll(-n); break;
      case 'r': { int t = std::min(n, rows), b = std::min(a.size() > 1 && a[1] ? a[1] : rows, rows); if (b > t) { top_ = t - 1; bottom = b - 1; x = y = 0; } break; }
      case 'J': for (auto& q : *g) q.assign(cols, Cell{' ', 1, -1, bg}); break;
      case 'b': for (int i = 0; i < n; i++) put(last, lastw); break;
      case 'm':
        for (size_t i = 0; i < a.size(); i++) {
          int v = a[i];
          if (v == 0) fg = bg = -1;
          else if (v == 38 || v == 48) {
            int c = 0;
            if (i + 2 < a.size() && a[i + 1] == 5) { c = a[i + 2]; i += 2; }
            else if (i + 4 < a.size() && a[i + 1] == 2) { c = 1 << 24 | a[i + 2] << 16 | a[i + 3] << 8 | a[i + 4]; i += 4; }
            else { complain("terminal: SGR %s", p.c_str()); return; }
            (v == 38 ? fg : bg) = c;
          }
          else if (v >= 30 && v <= 37) fg = v - 30;
          else if (v >= 90 && v <= 97) fg = v - 82;
          else if (v >= 40 && v <= 47) bg = v - 40;
          else if (v >= 100 && v <= 107) bg = v - 92;
          else if (v == 49) bg = -1;
          else complain("terminal: SGR %s", p.c_str());
        }
        break;
      case 't': if (a[0] == 18) say("\x1b[8;" + std::to_string(rows) + ";" + std::to_string(cols) + "t"); else complain("terminal: CSI %s t", p.c_str()); break;
      case 'n': if (a[0] == 5) say("\x1b[0n"); else complain("terminal: CSI %s n", p.c_str()); break;
      default: complain("terminal: CSI %s %c", p.c_str(), f);
    }
  }
  u32 rgb(int c, u32 def) const { if (c < 0) return def; if (c >> 24) return c & 0xFFFFFF; auto it = pal.find(c); return it == pal.end() ? 0xFF00FF : it->second; }
  // what the eye sees: kind 0 pixels (a = top, b = bottom), 1 text (ch, a = fg, b = bg), 2 right half
  void look(int r, int c, int& kind, u32& ch, u32& a, u32& b) const {
    const Cell& q = (*g)[r][c]; u32 f = rgb(q.fg, 0xFFFFFF), k = rgb(q.bg, 0); kind = 0; ch = 0;
    if (q.w == 0) kind = 2;
    else if (q.ch == ' ') a = b = k;
    else if (q.ch == 0x2588) a = b = f;
    else if (q.ch == 0x2580) { a = f; b = k; }
    else if (q.ch == 0x2584) { a = k; b = f; }
    else { kind = 1; ch = q.ch; a = f; b = k; }
  }
} term;

// ---------------------------------------------------------------- the clock
static std::deque<u8> rx;                       // bytes on their way to the FPGA
static std::deque<u8> fifo;                     // transmit FIFO when a baud rate is set
static u64 rx_free = 0, tx_free = 0, byte_time = 0;
static const u64 SLOT = 400000;                 // clocks per tick when a baud rate is set (the board has 2.7 million)
static bool reading = false, dbg_on = false, held = false; static int every = 1;
static bool tapped = false; static string tap;    // "line": somebody else is the terminal and gets the bytes as they are
static void to_terminal(u8 b) { if (tapped) tap += (char)b; else if (reading) term.feed(b); }
static int ms_left = 0, ms_acc = 0; static u64 ms_next = 0, ticks_done = 0;
static vector<std::pair<string, int>> funcs;    // sorted by address
static u64 instr[32], prof_on = 0; static std::map<int, u64> prof;
static string func_at(int pc) {
  string s = "?"; for (auto& f : funcs) { if (f.second > pc) break; s = f.first; } return s;
}

#ifdef BOARD
static const int BIT = 40;                      // clocks per bit: 2 Mbaud
static int rx_sh, tx_n = -1, tx_sh; static u64 rx_at = 0, tx_at; static bool rx_on = false; static u32 pins_was = ~0u; static FILE* pinlog = nullptr;
static void step() {
  if (!rx_on && !rx.empty()) { rx_sh = 1 << 9 | rx.front() << 1; rx.pop_front(); rx_at = cycles; rx_on = true; }
  if (rx_on) { u64 k = (cycles - rx_at) / BIT; if (k > 9) rx_on = false; else top->rxd = rx_sh >> k & 1; }
  top->clk = 0; top->eval(); top->clk = 1; top->eval(); cycles++;
  flash.pins(top->spi_cs_n, top->spi_sck, top->spi_mosi);
  if (tx_n < 0) { if (!top->txd) { tx_n = 0; tx_at = cycles; tx_sh = 0; } }
  else if (cycles - tx_at == (u64)(tx_n + 1) * BIT + BIT / 2) {                  // the middle of a bit
    if (tx_n < 8) tx_sh |= top->txd << tx_n++;
    else { if (!top->txd) complain("serial line: no stop bit"); to_terminal(tx_sh); tx_n = -1; }
  }
  u32 v = top->txd | top->led << 1 | top->rgb << 5 | top->spi_cs_n << 17 | top->spi_sck << 18 | top->spi_mosi << 19;
  if (pinlog && v != pins_was) { u64 q = cycles << 20 | v; fwrite(&q, 8, 1, pinlog); }
  pins_was = v;
  if (ctx->gotError() || ctx->gotFinish()) { printf("ERROR (%s): the chip stopped\n", where.c_str()); exit(1); }
}
static u64 busiest = 0, busy_sum = 0, busy_n = 0;
static bool tick() { for (u64 end = cycles + 8000000 / 3; cycles < end;) step(); ticks_done++; return true; }
static u16 bus_read(u16) { complain("there is no way to look into the chip"); return 0; }
static void bus_write(u16, u16) { bus_read(0); }
#else
static void step() {
  top->ms = 0;
  if (ms_left > 0 && cycles >= ms_next) { top->ms = 1; ms_left--; ms_next = cycles + 64; }
  top->rx_valid = 0;
  if (!rx.empty() && cycles >= rx_free) { top->rx_valid = 1; top->rx_data = rx.front(); rx.pop_front(); rx_free = cycles + 270; }
  if (byte_time) {
    top->tx_ready = fifo.size() < 2048; top->tx_low = fifo.size() < 512;
    if (!fifo.empty() && cycles >= tx_free && !held) { to_terminal(fifo.front()); fifo.pop_front(); tx_free = cycles + byte_time; }
  } else { top->tx_ready = !held; top->tx_low = 1; }
  top->clk = 0; top->eval();
  if (top->tx_valid && top->tx_ready) { if (byte_time) fifo.push_back(top->tx_data); else to_terminal(top->tx_data); }
#if VM_TRACE
  if (wave) wave->dump(cycles * 2);
#endif
  top->clk = 1; top->eval(); cycles++;
#if VM_TRACE
  if (wave) wave->dump(cycles * 2 - 1);
#endif
  flash.pins(top->spi_cs_n, top->spi_sck, top->spi_mosi);
  if (top->dbg_valid && dbg_on) { printf("  [dbg] tick %llu thread %d: %d (0x%04x)\n", (unsigned long long)ticks_done, top->dbg_tid, (int16_t)top->dbg_data, top->dbg_data); fflush(stdout); }
  if (ctx->gotError() || ctx->gotFinish()) { printf("ERROR (%s): the core stopped\n", where.c_str()); exit(1); }
}

static u64 busiest = 0, busy_sum = 0, busy_n = 0;
static bool tick() {                             // one tick of the world; false if the machine hangs
  u64 t0 = cycles; bool was = held; if (every > 1 && ticks_done % every) held = true;
  struct Back { bool v; ~Back() { held = v; } } back{was};
  top->tick = 1; ms_acc += 100; ms_left = ms_acc / 3; ms_acc %= 3; ms_next = cycles; step(); top->tick = 0;
  u64 settled = 0;
  while (true) {
    step();
    if (!settled && top->settled && cycles > t0 + 4) { settled = cycles - t0; busiest = std::max(busiest, settled); busy_sum += settled; busy_n++; }
    bool done = held || byte_time ? settled != 0 : (bool)top->idle && settled;
    if (byte_time) done = done && cycles - t0 >= SLOT;
    if (done && ms_left == 0 && rx.empty()) break;
    if (cycles - t0 > 12000000) { complain("tick %llu does not end (threads never sleep?)", (unsigned long long)ticks_done); return false; }
  }
  ticks_done++;
  if (held && ticks_done % 30 == 0 && term.there) term.say("\x1b[0n");
  return true;
}

static u16 bus_read(u16 a) {
  if (!R->clawd_core__DOT__cpu_idle) complain("peek while threads run");
  R->clawd_core__DOT__u_cpu__DOT__sim_re = 1; R->clawd_core__DOT__u_cpu__DOT__sim_addr = a;
  for (int i = 0; i < 9; i++) step();
  u16 v = a < 0x1000 ? R->clawd_core__DOT__u_cpu__DOT__dram_q : R->clawd_core__DOT__bus_rdata;
  R->clawd_core__DOT__u_cpu__DOT__sim_re = 0; for (int i = 0; i < 8; i++) step();
  return v;
}
static void bus_write(u16 a, u16 v) {
  R->clawd_core__DOT__u_cpu__DOT__sim_we = 1; R->clawd_core__DOT__u_cpu__DOT__sim_addr = a; R->clawd_core__DOT__u_cpu__DOT__sim_wdata = v;
  step(); R->clawd_core__DOT__u_cpu__DOT__sim_we = 0; for (int i = 0; i < 8; i++) step();
}
#endif

// ---------------------------------------------------------------- names of variables and registers
struct Sym { int base, words, stride; std::map<string, int> fields; };
static std::map<string, Sym> syms;
static std::map<string, int> consts;
static void load_syms(const char* file) {
  std::ifstream f(file); string line;
  while (std::getline(f, line)) {
    std::stringstream s(line); string kind, name; s >> kind >> name;
    if (kind == "v") { Sym y; s >> y.base >> y.words >> y.stride; string q; while (s >> q) { size_t c = q.find(':'); y.fields[q.substr(0, c)] = atoi(q.c_str() + c + 1); } syms[name] = y; }
    if (kind == "c") { int v; s >> v; consts[name] = v; }
    if (kind == "f") { int v; s >> v; funcs.push_back({name, v}); }
  }
  std::sort(funcs.begin(), funcs.end(), [](auto& a, auto& b) { return a.second < b.second; });
}
static bool number(const string& s, int& v) {
  char* e; if (s.empty()) return false;
  v = strtol(s.c_str(), &e, 0); if (!*e) return true;
  auto it = consts.find(s); if (it != consts.end()) { v = it->second; return true; } return false;
}
static bool address(const string& s, int& a) {
  if (s[0] == '0' && s.size() > 1 && s[1] == 'x') { a = strtol(s.c_str(), 0, 16); return true; }
  string n = s, idx, field; size_t b = s.find('['), d = s.find('.');
  if (d != string::npos) { field = s.substr(d + 1); n = s.substr(0, d); }
  if (b != string::npos) { size_t e = s.find(']'); idx = s.substr(b + 1, e - b - 1); n = s.substr(0, b); }
  auto it = syms.find(n); if (it == syms.end()) { complain("no variable '%s'", n.c_str()); return false; }
  int i = 0; if (!idx.empty() && !number(idx, i)) { complain("bad index '%s'", idx.c_str()); return false; }
  a = it->second.base + i * it->second.stride;
  if (!field.empty()) { auto f = it->second.fields.find(field); if (f == it->second.fields.end()) { complain("no field '%s'", field.c_str()); return false; } a += f->second; }
  return true;
}

// ---------------------------------------------------------------- pictures: written raw, sim/shot.py draws them
static void snap(FILE* f) {
  u16 h[2] = {(u16)term.cols, (u16)term.rows}; fwrite(h, 2, 2, f);
  for (int r = 0; r < term.rows; r++) for (int c = 0; c < term.cols; c++) {
    int k; u32 ch = 0, a = 0, b = 0; term.look(r, c, k, ch, a, b); u32 q[3] = {(u32)k << 24 | ch, a, b}; fwrite(q, 4, 3, f);
  }
}
static string text_rows() {
  string o;
  for (int r = 0; r < term.rows; r++) {
    string l; bool any = false;
    for (int c = 0; c < term.cols; c++) {
      int k; u32 ch, a, b; term.look(r, c, k, ch, a, b);
      if (k == 2) continue;
      if (k != 1) { l += ' '; continue; }
      any = true;
      if (ch < 0x80) l += (char)ch; else if (ch < 0x800) { l += (char)(0xC0 | ch >> 6); l += (char)(0x80 | (ch & 63)); } else { l += (char)(0xE0 | ch >> 12); l += (char)(0x80 | (ch >> 6 & 63)); l += (char)(0x80 | (ch & 63)); }
    }
    if (any) { while (!l.empty() && l.back() == ' ') l.pop_back(); o += (r < 10 ? " " : "") + std::to_string(r) + "|" + l + "\n"; }
  }
  return o;
}
static string flat() { string s = text_rows(), o; for (size_t i = 0; i < s.size(); i++) if (!(s[i] == ' ' && !o.empty() && o.back() == ' ')) o += s[i]; return o; }

// The terminal must show what the machine believes it shows: HARDWARE.md section 14.
static u16 cptable[1024];
#ifdef BOARD
static void check() { bus_read(0); }
#else
static void check() {
  if (!term.there || !R->clawd_core__DOT__present) { complain("check: no terminal"); return; }
#define ROW(x) top->rootp->clawd_core__DOT__u_term__DOT__u_row__DOT__##x##__DOT__mem
  auto& even = R->clawd_core__DOT__u_comp__DOT__u_even__DOT__mem; auto& odd = R->clawd_core__DOT__u_comp__DOT__u_odd__DOT__mem;
  auto& sent = R->clawd_core__DOT__u_pal__DOT__u_sent__DOT__mem; auto& sty = R->clawd_core__DOT__u_term__DOT__u_stye__DOT__mem;
  auto& win = ROW(u_wine); auto& text = ROW(u_text);
  int ox = std::max(0, (term.cols - 160) / 2), oy = std::max(0, (term.rows - 50) / 2), bad = 0;
  auto sx = [](int v) { return (int)(int16_t)v; };
  for (int r = 0; r < 50 && r + oy < term.rows; r++) {
    int code[160], own[160], style[160];
    for (int c = 0; c < 160; c++) {
      code[c] = 0; own[c] = -1;
      for (int i = 5; i >= 0; i--) {
        auto w = [&](int f) { return (int)win[(0x20 + i * 8 + f) & 63]; };          // WIN starts at 0x19A0
        int x = sx(w(1)), y = sx(w(2)), ww = w(3) & 255, hh = w(4) & 255;
        if ((w(0) & 1) && c >= x && c < x + ww && r >= y && r < y + hh) { int v = text[(w(5) + (r - y) * ww + c - x) & 2047]; code[c] = v & 0xFFF; style[c] = v >> 12; if (code[c]) own[c] = i; break; }
      }
    }
    int lastcol = std::min(159, term.cols - 1 - ox);
    for (int c = 0; c <= lastcol; c++) {
      int kind = 0; u32 ch = 0, a, b;
      if (!code[c]) { a = r < 48 ? sent[even[r * 160 + c]] : sent[192]; b = r < 48 ? sent[odd[r * 160 + c]] : sent[192]; }
      else {
        int k = code[c]; u32 f = sent[sty[style[c]] & 255], g = sent[sty[style[c]] >> 8];
        auto wide = [&](int q) { return q >= 0 && q < 160 && code[q] >= 256 && code[q] != 0xFFF && own[q] == own[c]; };
        if (k == 0xFFF && wide(c - 1)) { kind = 2; a = b = 0; }
        else { if (k == 0xFFF || (k >= 256 && !(c < lastcol && code[c + 1] == 0xFFF && own[c + 1] == own[c]))) k = 32; if (k == 32) a = b = g; else { kind = 1; ch = k < 128 ? k : cptable[k - 128]; a = f; b = g; if (ch == 0x2588) { kind = 0; ch = 0; b = f; } } }
      }
      int k2; u32 ch2 = 0, a2 = 0, b2 = 0; term.look(r + oy, c + ox, k2, ch2, a2, b2);
      if (kind != k2 || (kind == 1 && ch != ch2) || (kind != 2 && (a != a2 || b != b2))) if (bad++ < 4) complain("check: cell row %d column %d shows kind %d U+%04X %06x/%06x, should be %d U+%04X %06x/%06x", r, c, k2, ch2, a2, b2, kind, ch, a, b);
    }
  }
  if (bad) complain("check: %d cells differ", bad); else printf("check ok\n");
}
#endif

// ---------------------------------------------------------------- keys
static const std::map<string, int> KEYS = {{"enter", 13}, {"space", 32}, {"esc", 27}, {"tab", 9}, {"backspace", 127}};
static void key(const string& n, int ev) {                                  // 1 press, 3 release
  static const string arrows = "ABCD", names[4] = {"up", "down", "right", "left"};
  bool rep = term.kitty && (term.keyboard & 2);
  for (int i = 0; i < 4; i++) if (n == names[i]) { if (ev == 1) term.say(string("\x1b[") + arrows[i]); else if (rep) term.say(string("\x1b[1;1:3") + arrows[i]); return; }
  int code; auto it = KEYS.find(n);
  if (it != KEYS.end()) code = it->second; else if (n.size() == 1) code = (u8)n[0]; else if (n.size() == 6 && n.substr(0, 5) == "ctrl-") code = n[5] | 0x1000; else { complain("unknown key '%s'", n.c_str()); return; }
  if (code & 0x1000) { if (ev == 1) { if (rep) term.say("\x1b[" + std::to_string(code & 255) + ";5u"); else term.say(string(1, (char)(code & 31))); } return; }
  if (rep) term.say("\x1b[" + std::to_string(code) + (ev == 3 ? ";1:3u" : "u")); else if (ev == 1) term.say(string(1, (char)code));
}

// ---------------------------------------------------------------- commands
static std::set<string> shots;
static bool run_ticks(int n) { for (int i = 0; i < n; i++) if (!tick()) return false; return true; }
static u64 st_ticks, st_bytes, st_frames, st_cycles;
static bool command(const vector<string>& w) {
  auto num = [&](size_t i, int def) { int v; if (i >= w.size()) return def; if (!number(w[i], v)) { complain("'%s' is not a number", w[i].c_str()); return def; } return v; };
  const string& c = w[0]; int before = errors;
  if (every > 1 && (c == "shot" || c == "text" || c == "check" || c == "expect")) { int e = every; every = 1; run_ticks(2); every = e; }
  if (c == "connect") {
    int co = 160, ro = 50; if (w.size() >= 3) { co = num(1, 160); ro = num(2, 50); }
    term.kitty = w.back() != "plain"; term.size(co, ro); term.g = &term.main_; term.modes.clear(); term.modes[7] = term.modes[25] = true; term.pal.clear(); term.fg = term.bg = -1; term.keyboard = 0; term.buf.clear();
    term.there = reading = true;
  } else if (c == "disconnect") term.there = reading = false;
  else if (c == "resize") { term.size(num(1, 160), num(2, 50)); term.g = &term.alt; if (term.kitty) term.say("\x1b[48;" + w[2] + ";" + w[1] + ";0;0t"); }
  else if (c == "ticks") run_ticks(num(1, 1));
  else if (c == "line") {                                                                                        // bytes in, ticks, bytes out
    if (w.size() > 2) for (size_t i = 0; i + 1 < w[2].size(); i += 2) term.reply->push_back((u8)std::stoi(w[2].substr(i, 2), nullptr, 16));
    tapped = true; run_ticks(num(1, 1)); string o; for (u8 b : tap) { o += "0123456789abcdef"[b >> 4]; o += "0123456789abcdef"[b & 15]; } tap.clear(); printf("line %s\n", o.c_str());
  }
  else if (c == "show") { int e = every; every = 1; run_ticks(num(1, 2)); every = e; }
  else if (c == "fast") { held = true; run_ticks(num(1, 1)); held = false; }
  else if (c == "every") every = std::max(1, num(1, 1));
#ifndef BOARD
  else if (c == "minutes") for (u64 n = num(1, 1) * 60000ull; n; n--) { ms_left = 1; ms_next = cycles; for (int i = 0; i < 12; i++) step(); }
#endif
  else if (c == "baud") { int b = num(1, 0); byte_time = b ? SLOT * 300 / b : 0; if (!b) while (!fifo.empty()) { to_terminal(fifo.front()); fifo.pop_front(); } }
  else if (c == "key") { key(w[1], 1); run_ticks(num(2, 2)); key(w[1], 3); run_ticks(1); }
  else if (c == "down") key(w[1], 1);
  else if (c == "up") key(w[1], 3);
  else if (c == "type") for (char q : w[1]) { key(string(1, q), 1); run_ticks(1); key(string(1, q), 3); run_ticks(1); }
  else if (c == "btn") { top->btn |= 1 << num(1, 0); run_ticks(num(2, 3)); top->btn &= ~(1 << num(1, 0)); run_ticks(1); }
  else if (c == "btndown") top->btn |= 1 << num(1, 0);
  else if (c == "btnup") top->btn &= ~(1 << num(1, 0));
  else if (c == "sw") { int b = 1 << num(1, 0); top->sw = num(2, 0) ? top->sw | b : top->sw & ~b; }
  else if (c == "mouse") {
    static bool down = false; string how = w.size() > 3 ? w[3] : "move"; int b = down ? 32 : 35; char end = 'M';
    if (how == "down") { b = 0; down = true; } if (how == "up") { b = 0; end = 'm'; down = false; } if (how == "wheelup") b = 64; if (how == "wheeldown") b = 65;
    int ox = std::max(0, (term.cols - 160) / 2), oy = std::max(0, (term.rows - 50) / 2);
    term.say("\x1b[<" + std::to_string(b) + ";" + std::to_string(num(1, 0) + 1 + ox) + ";" + std::to_string(num(2, 0) / 2 + 1 + oy) + end);
  }
  else if (c == "shot") { string f = w[1] + ".scr"; FILE* o = fopen(f.c_str(), "wb"); if (!o) complain("cannot write %s", f.c_str()); else { snap(o); fclose(o); printf("shot %s %d\n", w[1].c_str(), num(2, 6)); } }
  else if (c == "gif") {
    string f = w[1] + ".scr"; FILE* o = fopen(f.c_str(), "wb"); if (!o) { complain("cannot write %s", f.c_str()); return false; }
    int n = num(2, 60), s = num(3, 2); for (int i = 0; i < n; i++) { if (!tick()) break; if (i % s == 0) snap(o); } fclose(o); printf("gif %s %d %d\n", w[1].c_str(), s, num(4, 4));
  }
  else if (c == "text") printf("%s", text_rows().c_str());
  else if (c == "expect") { if (flat().find(w[1]) == string::npos) { complain("text \"%s\" is not on the screen:", w[1].c_str()); printf("%s", text_rows().c_str()); } }
  else if (c == "wait_text") { int n = num(2, 300), i = 0; while (flat().find(w[1]) == string::npos && i++ < n) if (!tick()) break; if (i > n) { complain("text \"%s\" did not come:", w[1].c_str()); printf("%s", text_rows().c_str()); } }
  else if (c == "peek") { for (size_t i = 1; i < w.size(); i++) { int a; if (address(w[i], a)) { u16 v = bus_read(a); printf("%s = %d (0x%04x)\n", w[i].c_str(), (int16_t)v, v); } } }
  else if (c == "dump") { int a; if (address(w[1], a)) { for (int i = 0; i < num(2, 16); i++) printf("%s%7d", i % 16 ? "" : i ? "\n" : "", (int16_t)bus_read(a + i)); printf("\n"); } }
  else if (c == "poke") { int a, v; if (address(w[1], a) && number(w[2], v)) bus_write(a, v); else complain("poke %s", w[1].c_str()); }
  else if (c == "assert" || c == "until") {
    int a, v; if (!address(w[1], a) || !number(w[3], v)) complain("bad %s", c.c_str());
    else {
      auto ok = [&]() { int q = (int16_t)bus_read(a); const string& o = w[2]; return o == "==" ? q == (int16_t)v : o == "!=" ? q != (int16_t)v : o == "<" ? q < v : o == "<=" ? q <= v : o == ">" ? q > v : q >= v; };
      int n = c == "until" ? num(4, 300) : 0; while (!ok() && n-- > 0) if (!tick()) break;
      if (!ok()) complain("%s is %d, expected %s %s", w[1].c_str(), (int16_t)bus_read(a), w[2].c_str(), w[3].c_str());
    }
  }
  else if (c == "check") check();
  else if (c == "stats") {
    u64 t = ticks_done - st_ticks, f = term.frames - st_frames, b = term.bytes - st_bytes; if (!t) t = 1;
    static const char* reg[] = {"SYS_CYC_ENT", "SYS_CYC_CPU", "SYS_CYC_PART", "SYS_CYC_LIFE", "SYS_CYC_CA", "SYS_CYC_COMP"};
    printf("%llu ticks, %llu frames, %llu bytes per frame, world busy %llu clocks on average, %llu at most;", (unsigned long long)t, (unsigned long long)f, (unsigned long long)(f ? b / f : 0), (unsigned long long)(busy_n ? busy_sum / busy_n : 0), (unsigned long long)busiest);
    for (auto r : reg) { int a; if (address(r, a)) printf(" %s %d", r + 8, bus_read(a) * 16); } printf("; %.0f clocks per tick simulated\n", (double)(cycles - st_cycles) / t);
    st_ticks = ticks_done; st_bytes = term.bytes; st_frames = term.frames; st_cycles = cycles; busiest = busy_sum = busy_n = 0;
  }
#ifdef BOARD
  else if (c == "clocks") for (int i = num(1, 1); i > 0; i--) step();
  else if (c == "pins") pinlog = fopen(w[1].c_str(), "wb");                     // every change of a pin with its clock
  else if (c == "reset") { top->ck_rst = 0; for (int i = 0; i < 5000000; i++) step(); top->ck_rst = 1; term.restart(); }
#else
  else if (c == "threads") {
    static const char* sn[] = {"-", "run", "sleep", "?"};
    for (int i = 0; i < 32; i++) {
      int s = R->clawd_core__DOT__u_cpu__DOT__st[i]; if (!s) continue;
      auto& q = R->clawd_core__DOT__u_cpu__DOT__u_ctx__DOT__mem[i];                 // {pc 15, tos 16, dsp 5, rsp 5}
      u64 v = (u64)q; printf("  thread %2d %-5s %s+%d stack %d calls %d\n", i, sn[s], func_at(v >> 26 & 0x7FFF).c_str(), 0, (int)(v >> 5 & 31), (int)(v & 31));
    }
  }
  else if (c == "reset") { top->rst = 1; for (int i = 0; i < 20; i++) step(); top->rst = 0; term.restart(); }
#endif
  else if (c == "dbg") dbg_on = w[1] == "on";
  else if (c == "flash") { if (w[1] == "save") { std::ofstream f(w[2], std::ios::binary); f.write((char*)flash.mem.data(), flash.mem.size()); } else { std::ifstream f(w[2], std::ios::binary); if (!f.read((char*)flash.mem.data(), flash.mem.size())) complain("cannot read %s", w[2].c_str()); } }
  else if (c == "echo") printf("%s\n", w.size() > 1 ? w[1].c_str() : "");
  else complain("unknown command '%s'", c.c_str());
  fflush(stdout); return errors == before;
}
static vector<string> split(const string& s) {
  vector<string> w; string q; bool in = false, have = false;
  for (char c : s) { if (c == '"') { in = !in; have = true; } else if (!in && isspace((u8)c)) { if (have) w.push_back(q); q.clear(); have = false; } else { q += c; have = true; } }
  if (have) w.push_back(q); return w;
}

int main(int argc, char** argv) {
  ctx = new VerilatedContext; ctx->commandArgs(argc, argv); ctx->fatalOnError(false); ctx->randReset(0);
  string cmds, file; bool have = false;
  for (int i = 1; i < argc; i++) { string a = argv[i]; if (a == "-c") { cmds = argv[++i]; have = true; } else if (a == "--trace") {
#if VM_TRACE
    ctx->traceEverOn(true); wave = new VerilatedFstC;
#endif
    ++i; } else if (a[0] != '+') file = a; }
  top = new Chip(ctx);
#if VM_TRACE
  if (wave) { top->trace(wave, 99); for (int i = 1; i < argc; i++) if (!strcmp(argv[i], "--trace")) wave->open(argv[i + 1]); }
#endif
  load_syms("build/sym.txt");
  { std::ifstream f("mem/cptable.mem"); string l; int i = 0; while (i < 1024 && std::getline(f, l)) cptable[i++] = strtoul(l.c_str(), 0, 16); }
  term.reply = &rx; term.size(160, 50);
#ifdef BOARD
  top->ck_rst = top->rxd = top->spi_miso = 1;
#else
  top->baud = 20000; top->spi_miso = 1; top->rst = 1; for (int i = 0; i < 20; i++) step(); top->rst = 0; for (int i = 0; i < 3000; i++) step();
#endif
  auto t0 = std::chrono::steady_clock::now();
  int line = 0; std::istringstream one(cmds); std::ifstream in; if (!have && !file.empty() && file != "-") { in.open(file); if (!in) { printf("cannot read %s\n", file.c_str()); return 2; } }
  std::istream& src = have ? (std::istream&)one : file.empty() || file == "-" ? std::cin : (std::istream&)in; string l;
  while (std::getline(src, l, have ? ';' : '\n')) {
    line++; auto w = split(l); if (w.empty() || w[0][0] == '#') continue;
    where = "line " + std::to_string(line) + ": " + l; if (w[0] == "quit") break; command(w);
    if (!have && (file.empty() || file == "-")) { printf(".\n"); fflush(stdout); }                                // an answer is complete
  }
  double s = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
  printf("%s: %llu ticks, %.1f million clocks, %.0f s (%.2f MHz, %.1f ticks/s)%s\n", errors ? "FAILED" : "PASS", (unsigned long long)ticks_done, cycles / 1e6, s, cycles / 1e6 / s, ticks_done / s, errors ? (", " + std::to_string(errors) + " errors").c_str() : "");
#if VM_TRACE
  if (wave) wave->close();
#endif
#ifdef BOARD
  if (pinlog) fclose(pinlog);
#endif
  top->final(); return errors ? 1 : 0;
}
