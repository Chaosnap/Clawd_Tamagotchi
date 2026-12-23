#!/usr/bin/env python3
"""Shows CLAWD.OS by itself, for recording the screen: finds the way, presses the keys and plays the mini games.

    python3 tools/present.py --window            in a kitty window of the right size; waits for Space, then the show runs, about seven minutes
    python3 tools/present.py --window --short    about three and a half minutes
    python3 tools/present.py --window garden river      only these scenes; --list names them all

Space stops and goes on, N goes on to the next scene, Ctrl-Q ends it. The world, the picture and all the rules are the board's. The script sees no more
than you do, and nothing on the screen is its own but the two lines below the picture. It does not touch saved games and never begins a new world."""
import gzip
import os
import re
import select
import struct
import sys
import time

import play
from pilot import BUGS, CIRCUITS, COLS, FOREST, GARDEN, KITCHEN, LAB, MINE, RIVER, ROOM, ROWS, RUNNER, SHOP, STUDIO, TANK, TICKS, Lost, Pilot

BELOW = 4                                                      # rows below the picture
RECORD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "present.rec")
INK, CREAM, TAN, CRAB = (28, 22, 34), (245, 230, 194), (211, 164, 104), (217, 120, 87)


class Next(Exception):
    """the user wants to see the next scene"""


class Quit(Exception):
    """the user has seen enough"""


def rgb(c, layer=38):
    return "\x1b[%d;2;%d;%d;%dm" % ((layer,) + c)


def width(s):
    return sum(2 if "\u2e80" <= c < "\uffe8" else 1 for c in s)


# ---------------------------------------------------------------------------------------------------------------------------- the board
class Record:
    """keeps what went over the line and when, so that one can find out later why something went wrong (sim/show.py --replay)"""
    def __init__(self, path=RECORD):
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            self.file = gzip.open(path, "wb", 1)
        except OSError:
            self.file = None

    def __call__(self, now, kind, data):
        if self.file and data:
            self.file.write(struct.pack("<dcI", now, kind, len(data)) + data)
            if kind == b"#":
                self.file.flush()

    def close(self):
        if self.file:
            self.file.close()


class Line:
    """the serial line and the window, time in ticks of the world"""
    def __init__(self, fd, first):
        self.fd, self.first, self.record = fd, first, Record()

    def now(self):
        return time.monotonic() * TICKS

    def size(self):
        return tuple(os.get_terminal_size())

    def typed(self):
        return os.read(0, 4096) if select.select([0], [], [], 0)[0] else b""

    def swap(self, out, end):
        self.record(self.now(), b">", out)
        while out:
            try:
                out = out[os.write(self.fd, out):]
            except BlockingIOError:
                select.select([], [self.fd], [], 0.05)
        data, self.first = self.first, b""
        if not data and select.select([self.fd], [], [], max(0.0, (end - self.now()) / TICKS))[0]:
            data = os.read(self.fd, 65536)
            if not data:
                raise ConnectionError
        self.record(self.now(), b"<", data)
        return data


# ------------------------------------------------------------------------------------------------------------------------------ the show
class Show(Pilot):
    KEY = re.compile(rb"\x1b\[([<?]?)([\d;:]*)([A-Za-z~])|\x1b[^\[]?|[^\x1b]")

    def __init__(self, link, paint, captions=True):
        super().__init__(link)
        self.paint, self.captions, self.curtain = paint, captions, "closed"
        self.got, self.again, self.below, self.lines, self.fresh, self.wiped = 0, 0.0, 0, ("", "", ""), False, False
        self.keys, self.paused, self.deaf, self.waits, self.go, self.en, self.failed = b"", False, False, False, False, False, []
        self.look()

    def t(self, zh, en):
        return en if self.en else zh

    # ---- what the window shows
    def look(self):
        """has the window changed? The board is told of a smaller one, the rest belongs to the captions"""
        cols, rows = self.link.size()
        below = min(BELOW, rows - ROWS) if self.captions else 0
        self.below = below if below > 1 else 0
        if self.size != (cols, rows - self.below):
            self.size, self.fresh = (cols, rows - self.below), True

    def take(self, data):
        marks = self.eyes.feed(data)
        if self.curtain == "opening":                          # the board begins a new picture: from here on it can be seen
            at = next((at for what, at in marks if what == "init"), None)
            if at is None:
                return
            self.curtain = "open"
            self.paint.put(b"\x1b\\\x1b[?1049h", True)
            data, marks, self.fresh, self.wiped = data[at:], [(what, a - at) for what, a in marks if a > at], True, True
        if self.curtain != "open" or not data:
            return
        self.got, cut = self.got + len(data), 0
        for what, at in marks:
            if what == "init":
                self.fresh = self.wiped = True
            elif self.fresh:                                   # between two pictures is the place for a line of our own
                self.paint.put(data[cut:at])
                self.wiped, cut = False, at
                self.draw()
        self.paint.put(data[cut:])
        if self.got - self.paint.shown > play.HOLD and time.time() > self.again:       # the window is slower than the board: let it wait a moment
            self.out += play.XOFF
            self.again = time.time() + play.PAUSE

    def draw(self):
        self.fresh = False
        if not self.below:
            return
        (what, text, fact), left, top = self.lines, self.eyes.ox + 1, self.eyes.oy + ROWS + 1
        if self.paused:
            fact = self.t("已暂停 · 空格继续", "paused · Space goes on")
        rows = [("", 0), (rgb(CRAB) + "\x1b[1m" + what + "\x1b[22m" + rgb(CREAM) + ("  " + text if text else ""), width(what) + (width(text) + 2 if text else 0)), (rgb(TAN) + fact, width(fact)), ("", 0)]
        rows = rows[1:1 + self.below] if self.below < BELOW else rows
        b = "\x1b7\x1b[0m" + rgb(INK, 48)
        for i, (s, w) in enumerate(rows[:self.below]):
            pad = max(0, COLS - w)
            b += "\x1b[%d;%dH" % (top + i, left) + " " * (pad // 2) + s + " " * (pad - pad // 2)
        self.paint.put((b + "\x1b8").encode(), True)

    def caption(self, what, text="", fact=""):
        self.lines, self.fresh = (what, text, fact), True

    def notice(self, *lines):
        """text on the curtain"""
        cols, rows = self.link.size()
        b = "\x1b[?1049h\x1b[0m" + rgb(INK, 48) + "\x1b[2J\x1b[?25l"
        for i, s in enumerate(lines):
            b += "\x1b[%d;%dH" % (max(1, rows // 2 - len(lines) + 1 + i * 2), max(1, (cols - width(s)) // 2 + 1)) + rgb((CRAB, CREAM, TAN)[min(i, 2)]) + s
        self.paint.put(b.encode(), True)

    def open(self):
        """lifts the curtain: the board paints everything anew, and that is the first thing to be seen"""
        self.curtain = "opening"
        self.out += b"\x0c"
        if not self.until(lambda: self.curtain == "open", 90):
            raise Lost("picture")

    # ---- the user
    def typed(self):
        self.keys += self.link.typed()
        i = 0
        for m in self.KEY.finditer(self.keys):
            if m.end() == len(self.keys) and m[0][:1] == b"\x1b" and m[3] is None:
                break                                          # the rest of it is still on its way
            i = m.end()
            key, mods, event = m[0], 0, 1
            if m[3]:
                if m[1] or m[3] not in b"uC":
                    continue                                   # an answer of the terminal, the mouse, another key
                p = [x.split(b":") for x in m[2].split(b";")]
                mods = int(p[1][0] or 1) - 1 if len(p) > 1 else 0
                event = int(p[1][1] or 1) if len(p) > 1 and len(p[1]) > 1 else 1
                key = b"right" if m[3] == b"C" else bytes([int(p[0][0])]) if p[0][0].isdigit() and int(p[0][0]) < 128 else b""
            if event != 1:
                continue
            if key in (b"\x11", b"\x03") or key in (b"q", b"c") and mods & 4:
                self.keys = b""
                raise Quit
            if self.deaf:
                continue
            if self.waits:
                self.go = self.go or key in (b" ", b"\r", b"n", b"right")
            elif key == b" ":
                self.paused, self.fresh = not self.paused, True
            elif key in (b"n", b"N", b"right"):
                self.keys, self.paused, self.fresh = self.keys[i:], False, True
                raise Next
        self.keys = self.keys[i:]

    def tick(self):
        super().tick()
        self.look()
        self.typed()
        if self.paused:
            keep, since = self.held, self.link.now()
            self.hold()
            while self.paused:
                super().tick()
                self.look()
                self.typed()
            self.stopped += self.link.now() - since
            self.hold(*keep)

    def note(self, s):
        if getattr(self.link, "record", None):
            self.link.record(self.link.now(), b"#", s.encode())

    # ---- behind the curtain
    def prepare(self):
        """he stands in his room in daylight, wherever he was"""
        self.notice("CLAWD.OS", "正在连接…… / Connecting …")
        if not self.until(lambda: self.eyes.frames > 1, 150):
            raise Lost("picture")
        if any(c[1] >= 1 << 24 or c[2] >= 1 << 24 for row in self.eyes.grid for c in row):
            sys.exit("Please set the terminal colours to \"palette\" first (menu, settings, last entry) / 请先在 菜单 → 设置 → 终端颜色 里换回“调色板”。")
        self.waits = True
        self.calm(1200)
        self.en = self.eyes.text(48, 1, 6) == "Clawd"
        self.notice("CLAWD.OS", self.t("正在准备，请稍等……", "Getting ready …"))
        self.tap("x")                                          # in a new world he introduces himself at the first key
        self.until(lambda: self.panel() == "talk", 45)
        self.calm()
        self.lose_track()
        self.morning()
        self.travel(ROOM)
        self.go = False

    def morning(self):
        """at night or when he is tired he may sleep first; Space does without"""
        for _ in range(14):
            clock, rest = self.clock(), self.eyes.text(48, 47, 62).count("█")
            if self.go or clock is None or 330 <= clock < 1200 and rest > 3:
                return
            self.do(ROOM, "sleep", self.busy)
            end = self.now() + 1500
            while self.now() < end and not self.free() and not self.go:
                self.notice(self.t("小克先睡一觉，天亮了再开始", "He sleeps until the morning first"), self.eyes.text(48, 153, 159).strip(), self.t("空格：不等了，现在就开始", "Space: do not wait"))
                self.wait(15)
            self.calm()

    def ready(self, minutes):
        self.go = False
        self.notice(self.t("准备好了", "Ready"), self.t("打开录屏（Cmd + Shift + 5），再按空格开始", "Start recording (Cmd + Shift + 5), then press Space"),
                    self.t(f"大约 {minutes} 分钟 · 空格 暂停 / 继续 · N 下一幕 · Ctrl-Q 离开", f"about {minutes} minutes · Space: pause · N: next scene · Ctrl-Q: leave"))
        again = self.now() + 600
        while not self.go:
            self.tick()
            if self.now() > again:                             # left alone for long he would go his own way
                self.tap("x")
                again = self.now() + 600

    # ---- one scene after the other
    def perform(self, names):
        self.waits = False
        self.notice()
        self.wait(20)
        if names[0] == "title":
            for _ in range(3):
                try:
                    self.to_title()
                    break
                except Lost:
                    self.calm()
        self.open()
        for name in names:
            scene, zh, en = SCENES[name]
            self.caption(*(en if self.en else zh))
            self.note(name)
            try:
                scene(self)
                if name != "end":
                    self.calm()
                continue
            except Next:
                pass
            except Lost as err:
                self.failed.append((name, str(err)))
                self.note(f"LOST {name}: {err}")
            for _ in range(4):                                 # out of whatever that was, and find out where he is
                try:
                    self.calm()
                    break
                except (Lost, Next):
                    pass
            self.lose_track()

    def bye(self):
        """the board puts the terminal in order; the world goes on"""
        self.deaf = True
        self.hold()
        self.out += b"\x1b[113;5u"
        end = self.link.now() + 12
        while self.link.now() < end:
            out, self.out = self.out, b""
            self.take(self.link.swap(out, end))


# ------------------------------------------------------------------------------------------------------------------------------ the scenes
def title(s):
    if s.here() is not None:
        s.to_title()
    s.until(s.title, 200)                                      # the letters fall
    s.wait(130)
    s.enter()
    s.wait(20)


def room(s):
    s.do(ROOM, "play", s.busy)
    s.through(420)


def code(s):
    s.do(STUDIO, "write code", s.busy)
    s.through(700)


def server(s):
    s.do(STUDIO, "look at the server", lambda: s.panel() == "gauges")
    s.wait(200)
    s.back()


def cabinet(s, game, *names):
    s.do(STUDIO, "arcade", lambda: s.panel() == "list")
    s.wait(20)
    s.choose(*names, pause=12)
    if not s.until(lambda: s.game() == game, 90):
        raise Lost(names[-1])
    s.wait(4)


def runner(s):
    cabinet(s, RUNNER, "螃蟹快跑", "Crab Runner")
    for _ in range(3):
        begin = s.now()
        s.runner(720)
        if s.now() - begin > 330 or s.panel() != "over":
            break
        s.wait(45)                                             # that was a short one: once more
        s.tap("space")
        s.until(lambda: s.panel() is None, 60)
        s.wait(4)
    s.leave_game()


def bugs(s):
    cabinet(s, BUGS, "捉虫", "Bug Hunt")
    s.bugs(720)
    s.leave_game()


def circuit(s):
    s.do(LAB, "circuit puzzle", lambda: s.game() == CIRCUITS)
    s.wait(25)
    s.circuit(2, 1500)
    s.wait(25)
    s.leave_game(20)


# strokes of CLAWD in the tank, x from 0 to 124, y from 0 to 30
LETTERS = (((18, 4), (10, 0), (2, 6), (0, 15), (2, 24), (10, 30), (18, 26)), ((28, 0), (28, 30), (42, 30)), ((48, 30), (56, 0), (64, 30)), ((51, 20), (61, 20)),
           ((70, 0), (75, 30), (81, 10), (87, 30), (92, 0)), ((102, 30), (102, 0), (114, 3), (120, 15), (114, 27), (102, 30)))
SAND, WATER, SEEDS, LAVA, FIRE, OIL, POWDER, ACID, ICE, WOOD = range(10)


def lead(s, points, speed, pour=True):
    """leads the pointer along a line, he follows on his balloon; pours on the way"""
    x, y = points[0]
    s.mouse(x, y)
    s.wait(24)
    if pour:
        s.mouse(x, y, event="press")
        s.wait(3)
    for to in points[1:]:
        n = max(1, int(max(abs(to[0] - x), abs(to[1] - y)) / speed))
        for k in range(1, n + 1):
            s.mouse(round(x + (to[0] - x) * k / n), round(y + (to[1] - y) * k / n), button=pour)
            s.tick()
        x, y = to
        s.wait(5)                                              # he is a little behind: let him get to the corner
    if pour:
        s.mouse(x, y, event="release")
        s.wait(2)


def material(s, k):
    x = 18 + k * 10
    s.mouse(x, 12)
    s.wait(12)
    s.mouse(x, 3)
    s.wait(3)
    s.mouse(x, 3, event="press")
    s.wait(3)
    s.mouse(x, 3, event="release")
    s.wait(3)


def sandbox(s):
    s.do(LAB, "sand tank", lambda: s.game() == TANK)
    s.wait(25)
    material(s, WOOD)
    for stroke in LETTERS:
        lead(s, [(18 + x, 34 + y) for x, y in stroke], 2.4)
    material(s, POWDER)
    lead(s, [(16, 24), (142, 24)], 3)
    material(s, FIRE)
    lead(s, [(14, 82), (146, 82)], 4)                          # the powder on the ground, then the letters
    lead(s, [(144, 66), (20, 66)], 4)
    s.mouse(120, 16)
    s.wait(130)
    material(s, WATER)
    lead(s, [(20, 20), (140, 20), (20, 20)], 4)
    material(s, LAVA)
    lead(s, [(80, 24), (110, 24)], 2)
    s.wait(60)
    s.leave_game(0)


def kitchen(s):
    s.do(KITCHEN, "cook", lambda: s.panel() == "list")
    s.wait(25)
    for _ in range(6):
        if s.possible(s.cursor()):
            s.tap("space")
            s.timing()
            break
        s.move("down", 8)
    else:
        s.back()
    s.through(400)
    s.do(KITCHEN, "eat", s.busy)
    s.through(300)


def garden(s):
    s.do(GARDEN, "music", s.busy)
    s.wait(240)
    s.calm()
    for x in (152, 168, 184):                                  # three beds: whatever they need
        s.walk("right", lambda: s.x >= x - 2, 60)
        s.hold()
        s.wait(8)                                              # what the corner says is still about the last one
        for _ in range(3):
            s.reach(x, ("播种", "收获", "浇水", "看看", "sow", "harvest", "water", "look"), GARDEN)
            if s.hint() in ("看看", "look"):
                break
            s.hold("space")
            s.wait(2)
            s.hold()
            s.x = float(x)
            if s.until(lambda: s.panel() == "list" or s.chatting(), 40) and not s.chatting():      # which seeds? The first ones that he has
                s.wait(20)
                for _ in range(4):
                    if s.count(s.cursor()):
                        s.tap("space")
                        break
                    s.move("down", 8)
                else:
                    s.back()
                    return
            s.through(260)


def shop(s):
    s.do(SHOP, "dress up", lambda: s.panel() == "list")
    s.wait(25)
    for _ in range(13):
        s.move("down", 13)
    s.wait(20)
    s.back()
    s.wait(20)


def mine(s):
    s.do(FOREST, "go down", lambda: s.game() == MINE)
    s.wait(25)
    s.mine(600)
    s.leave_game(0)
    s.through(200)


def river(s):
    s.do(RIVER, "fish", s.busy)
    s.fish(700)
    s.through(300)


def colours(s):
    s.menu()
    s.wait(15)
    s.choose("设置", "Settings")
    if not s.until(lambda: s.entry(0).startswith(("色彩", "colours")), 60):
        raise Lost("Settings")
    s.wait(15)
    first = s.entry(0)
    try:
        for _ in range(4):
            was = s.entry(0)
            s.tap("space")
            s.until(lambda: s.entry(0) != was, 12)
            s.wait(48)
    finally:                                                   # they end as they were, whatever happens
        s.deaf = True
        for _ in range(4):
            if s.entry(0) == first:
                break
            was = s.entry(0)
            s.tap("space")
            s.until(lambda: s.entry(0) != was, 12)
        s.deaf = False
    s.back(2)


def end(s):
    s.to_title()
    s.waits, s.go = True, False
    while not s.go:
        s.tick()


SCENES = {                                                     # what is done, what the lines below the picture say
    "title": (title, ("CLAWD.OS", "一整个活着的像素世界，综合进一块硅片", "画面由 Arty A7-35T 实时生成，经一根 USB 线送来；脚本只负责按键和这两行字幕"),
              ("CLAWD.OS", "an entire living pixel world, synthesized into silicon", "drawn live by an Arty A7-35T and sent over one USB cable; the script only presses keys and writes these two lines")),
    "room": (room, ("小克的房间", "饿了会吃，困了会睡；没人管他，他就自己过日子", "每秒模拟 30 次，最多 64 个带物理的实体、512 个粒子、384 只生物"),
             ("Clawd's room", "he eats when he is hungry, sleeps when he is tired, and lives on by himself when nobody is there", "30 steps a second, up to 64 physical entities, 512 particles and 384 creatures")),
    "runner": (runner, ("螃蟹快跑", "跳过仙人掌和缺口，躲开蝙蝠", "六个小游戏共用同一套硬件引擎：图块、精灵、物理、粒子"),
               ("Crab Runner", "over the cacti and the gaps, under the bats", "all six mini games share the same engines: tiles, sprites, physics, particles")),
    "code": (code, ("写代码", "他就靠这个挣钱", "脚本用自创的 Pinch 语言写成，跑在为这个游戏设计的 32 线程处理器上"),
             ("Writing code", "this is how he earns his snacks", "the scripts are written in Pinch, a language made for this game, and run on a 32-thread processor made for it")),
    "server": (server, ("看服务器", "这个世界底下的机器，实时读数", "最忙的一拍也只用掉 11% 的时间：这颗芯片能以九倍速度运行这个世界"),
               ("The server", "live readings of the machine under this world", "the busiest tick takes 11 % of the time: this chip could run the world nine times as fast")),
    "circuit": (circuit, ("电路谜题", "转动导线，点亮每一盏灯", "题目由芯片随机生成；脚本和你一样，只看着画面解题"),
                ("Circuits", "turn the wires until every lamp is lit", "the chip makes up the boards; the script solves them from the picture alone, as you would")),
    "sandbox": (sandbox, ("粒子沙盒", "木头、火药、火、水、岩浆", "15 360 格元胞自动机，每一格都由硬件按同一套规则更新"),
                ("Sandbox", "wood, powder, fire, water, lava", "a cellular automaton of 15 360 cells, all updated by the same few laws in hardware")),
    "bugs": (bugs, ("捉虫", "别让虫子爬到内核", "虫子沿着硬件算出的流场找路"), ("Bug Hunt", "keep the bugs away from the kernel", "the bugs find their way along a flow field computed in hardware")),
    "kitchen": (kitchen, ("厨房", "指针停在金色处，菜才不会焦", "光就是调色板：黄昏、闪电、水面波光只改终端的颜色表，一个像素都不重发"),
                ("Kitchen", "stop the marker in the gold, or it burns", "light is the palette: dusk, lightning and ripples only change the colour table, not one pixel is sent again")),
    "garden": (garden, ("花园", "弹琴、播种、浇水，邻居们各过各的", "十一位邻居各占一个硬件线程；蝴蝶、甲虫和大鱼带着基因，真的在进化"),
               ("Garden", "music, seeds, and neighbours with lives of their own", "eleven neighbours, a hardware thread for each; butterflies, beetles and big fish carry genes and evolve")),
    "shop": (shop, ("帕古的店", "三十七套衣服，今天当谁呢？", "身体、眼睛、衣服、帽子是一层层精灵，由合成器当场叠起来"),
             ("Pagu's shop", "thirty-seven outfits: who shall he be today?", "body, eyes, clothes and hat are layers of sprites, put together on the fly by the compositor")),
    "mine": (mine, ("硅矿工", "朝着发亮的矿石挖，当心蝙蝠", "矿洞每天都不一样：先撒噪声，再让每一格随大流；灯光由八个并行的光照单元逐格算出"),
             ("Silicon Miner", "dig for what glitters, and mind the bats", "another cave every day, grown out of noise; eight light units in parallel work out how far the lamp reaches")),
    "river": (river, ("河边", "咬钩了就收线，别把线绷断", "河里的鱼是真的：总是钓走最大的，剩下的就越来越小"),
              ("River", "strike when it bites, and do not break the line", "the fish are real: always take the biggest, and only small ones are left")),
    "colours": (colours, ("换一套颜色", "全彩、掌机绿、琥珀、蓝晒", "只发变化：整屏 7.4 KB，小克走一步约 200 字节"),
                ("Colours", "full, pocket green, amber, print", "only changes are sent: a whole picture takes 7.4 KB, a step of his about 200 bytes")),
    "end": (end, ("关掉终端，世界照样运行", "", "github.com/Chaosnap/Clawd_Tamagotchi"), ("Close the terminal, and the world goes on", "", "github.com/Chaosnap/Clawd_Tamagotchi")),
}
SHORT = ("title", "code", "runner", "sandbox", "garden", "shop", "colours", "end")


def main():
    p = play.options(__doc__)
    p.add_argument("scene", nargs="*", help="only these scenes, in this order")
    p.add_argument("--short", action="store_true", help="the best of it, half as long")
    p.add_argument("--list", action="store_true", help="names all scenes")
    p.add_argument("--go", action="store_true", help="begins at once instead of waiting for Space")
    p.add_argument("--no-captions", action="store_true", help="no lines below the picture")
    p.add_argument("--device", help="serial device, found by itself if left out")
    a = p.parse_args()
    if a.list:
        for name, (_, zh, en) in SCENES.items():
            print(f"{name:9}{zh[0]}" + " " * (24 - width(zh[0])) + en[0] + ("" if name in SHORT else "   (not in --short)"))
        return 0
    wrong = [n for n in a.scene if n not in SCENES]
    if wrong:
        sys.exit(f"There is no scene {', '.join(wrong)}. There are: {' '.join(SCENES)}")
    names = a.scene or (SHORT if a.short else tuple(SCENES))
    if a.window:
        play.window(__file__, ROWS + (0 if a.no_captions else BELOW), a.size, [x for x in sys.argv[1:] if x != "--window"])
    play.room(ROWS)
    fd, _, first = play.connect(a.device, a.baud)
    show = None

    def work():
        nonlocal show
        paint = play.Painter()
        show = Show(Line(fd, first), paint, not a.no_captions)
        try:
            show.prepare()
            if not a.go:
                show.ready("3–4" if names == SHORT else 7 if len(names) == len(SCENES) else max(1, round(len(names) * 0.55)))
            show.perform(names)
        except Quit:
            pass
        except Lost as err:                                    # not even the beginning has worked
            show.failed.append(("start", str(err)))
        finally:
            try:
                show.bye()
            finally:
                paint.close()
                show.link.record.close()
    lost = play.on_stage(work)
    if lost:
        print("The line to the board is gone. / 和板子的连接断了。")
    for name, why in show.failed if show else ():
        print(show.t(f"没演成的一幕：{name}（找不到：{why}）", f"This scene did not work: {name} (not found: {why})"))
    if show and show.failed:
        print(show.t("经过都录在 build/present.rec 里。", "What happened is in build/present.rec."))
        return 1
    print("演示结束，世界照样运行。 / That was the show. The world goes on." if not lost else "")
    return lost


if __name__ == "__main__":
    sys.exit(play.run(main))
