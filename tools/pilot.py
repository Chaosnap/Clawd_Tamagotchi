"""Plays CLAWD.OS like somebody who sits in front of it: reads the screen and presses keys. It asks the board nothing that a person could not see.

Eyes turns the bytes of the board into cells, colours are numbers of assets/palette.py. Pilot finds the way through the world, works the menus and
plays the mini games. tools/present.py makes a show of it, sim/show.py tries that show on the simulated chip."""
import re

import wires

COLS, ROWS, TICKS = 160, 50, 30                                # the picture, and how often in a second the world moves
INK, UMBER, BARK, WOOD, OAK, PAPER, CRAB_M, CRAB, OCHRE, GOLD, LEMON, BUTTER, MOSS, SAGE, LEAF = 0, 3, 4, 5, 6, 10, 12, 13, 20, 21, 22, 23, 26, 27, 28
AZURE, PLUM, GRAPE, LILAC, SLATE, STEEL, SILVER, FOG, WHITE, GLOW_R, GLOW_Y, GLOW_C = 37, 39, 40, 41, 43, 44, 45, 46, 47, 60, 61, 63
BLANK = (" ", -1, -1)


class Eyes:
    """a small terminal; its cells are (character, colour of the text, colour behind it), the right half of a wide character is empty"""
    TOKEN = re.compile(rb"\x1b\[([0-9;?=]*)([@-~])|\x1b\][^\x1b]*\x1b\\|\x1b\\|\x08|[^\x00-\x1f\x7f]+")

    def __init__(self):
        self.size = self.told = (COLS, ROWS)                   # told: what the board has heard last, true from its next complete picture on
        self.frames, self.busy, self.tail, self.asked = 0, False, b"", []
        self.fg = self.bg = -1
        self.clear()

    def clear(self):
        cols, rows = self.size
        self.grid = [[BLANK] * cols for _ in range(rows)]
        self.x, self.y, self.last, self.top, self.bottom = 0, 0, " ", 0, rows - 1
        self.ox, self.oy = max(0, cols - COLS) // 2, max(0, rows - ROWS) // 2

    # ---- bytes
    def feed(self, data):
        """returns where in these bytes a picture is complete ("frame") and where the board sets up the terminal ("init")"""
        b, old, i, marks = self.tail + data, len(self.tail), 0, []
        while i < len(b):
            m = self.TOKEN.match(b, i)
            if not m:
                if b[i] == 27 and len(b) - i < 4096:
                    break                                      # the rest of it is still on its way
                i += 1
                continue
            j = m.end()
            if m[2]:
                what = self.order(m[1].decode(), m[2].decode())
                if what:
                    marks.append((what, j - old))
            elif b[i] == 8:
                self.x = max(0, min(self.x, self.size[0]) - 1)
            elif b[i] != 27:
                if j == len(b):                                # a character may be cut in two
                    k = j - 1
                    while k > i and b[k] & 0xC0 == 0x80:
                        k -= 1
                    if k + (1 if b[k] < 0xC0 else 2 if b[k] < 0xE0 else 3 if b[k] < 0xF0 else 4) > j:
                        j = k
                        if j == i:
                            break
                self.write(b[i:j].decode("utf-8", "replace"))
            i = j
        self.tail = b[i:]
        return marks

    def write(self, s):
        row, x, cols, fg, bg = self.grid[self.y], self.x, self.size[0], self.fg, self.bg
        for ch in s:
            w = 2 if "\u2e80" <= ch < "\uffe8" else 1
            x = min(x, cols - w)
            if x and not row[x][0]:
                row[x - 1] = (" ",) + row[x - 1][1:]
            row[x] = (ch, fg, bg)
            if w == 2:
                row[x + 1] = ("", fg, bg)
            x += w
            if x < cols and not row[x][0]:
                row[x] = (" ",) + row[x][1:]
        self.x, self.last = x, s[-1]

    def order(self, p, f):
        if p[:1] == "?":
            if p == "?2026":
                self.busy = f == "h"
                self.frames += f == "l"
                return "frame" if f == "l" else None
            if p == "?1049" and f == "h":
                self.size = self.told
                self.clear()
                return "init"
            if p == "?" and f == "u":
                self.asked.append("keys")
            return None
        if p[:1] == "=":
            return None
        a, (cols, rows), blank = [int(v or 0) for v in p.split(";")], self.size, (" ", -1, self.bg)
        n, row, x = max(1, a[0]), self.grid[self.y], min(self.x, self.size[0] - 1)
        if f == "m":
            self.colours(a)
        elif f == "H":
            self.y, self.x = min(n, rows) - 1, min(max(1, a[1] if len(a) > 1 else 1), cols) - 1
        elif f == "C":
            self.x = min(x + n, cols - 1)
        elif f == "G":
            self.x = min(n, cols) - 1
        elif f == "B":
            self.x, self.y = x, min(self.y + n, rows - 1)
        elif f == "b":
            self.write(self.last * n)
        elif f in "P@":
            n, self.x = min(n, cols - x), x
            if not row[x][0]:                                  # not through the middle of a wide character
                row[x - 1], row[x] = (" ",) + row[x - 1][1:], (" ",) + row[x][1:]
            if f == "P":
                del row[x:x + n]
                if x < len(row) and not row[x][0]:
                    row[x] = (" ",) + row[x][1:]
                row += [blank] * n
            else:
                row[x:x] = [blank] * n
                del row[cols:]
        elif f in "ST":
            for _ in range(min(n, rows)):
                a, b = (self.top, self.bottom) if f == "S" else (self.bottom, self.top)
                del self.grid[a]
                self.grid.insert(b, [BLANK] * cols)
        elif f == "r":
            self.top, self.bottom, self.x, self.y = n - 1, min(a[1] if len(a) > 1 and a[1] else rows, rows) - 1, 0, 0
        elif f == "J":
            self.grid = [[blank] * cols for _ in range(rows)]
        elif f == "t" and a == [18]:
            self.asked.append("size")
        elif f == "n" and a == [5]:
            self.asked.append("alive")
        return None

    def colours(self, a):
        i = 0
        while i < len(a):
            v = a[i]
            if v == 0:
                self.fg = self.bg = -1
            elif v in (38, 48):
                c = a[i + 2] if a[i + 1] == 5 else 1 << 24 | a[i + 2] << 16 | a[i + 3] << 8 | a[i + 4]
                self.fg, self.bg = (c, self.bg) if v == 38 else (self.fg, c)
                i += 2 if a[i + 1] == 5 else 4
            elif v < 40 or 90 <= v < 98:
                self.fg = v - 30 if v < 40 else v - 82
            else:
                self.bg = -1 if v == 49 else v - 40 if v < 50 else v - 92
            i += 1

    # ---- the picture: rows 0..47 of the world, 48 and 49 the strip below it; pixels are half a cell high
    def text(self, row, a=0, b=COLS):
        return "".join(c[0] for c in self.grid[self.oy + row][self.ox + a:self.ox + b])

    def ink(self, row, col):
        return self.grid[self.oy + row][self.ox + col][1] & 63

    def paper(self, row, col):
        return self.grid[self.oy + row][self.ox + col][2] & 63

    def pix(self, x, y):
        """number of a colour without the light on it, -1 where text stands"""
        ch, fg, bg = self.grid[self.oy + (y >> 1)][self.ox + x]
        c = bg if ch == " " else fg if ch == "\u2588" else (bg if y & 1 else fg) if ch == "\u2580" else (fg if y & 1 else bg) if ch == "\u2584" else -1
        return c & 63 if c >= 0 else -1


# ------------------------------------------------------------------------------------------------------------------------ the world
ROOM, STUDIO, KITCHEN, LAB, SHOP, GARDEN, FOREST, RIVER, MINE, BEACH, DIE, BUGS, RUNNER, CIRCUITS, TANK = range(15)
PLACES = (("小克的房间", "Clawd's room"), ("工作室", "Studio"), ("厨房", "Kitchen"), ("电子实验室", "Lab"), ("帕古的店", "Pagu's shop"), ("花园", "Garden"), ("森林", "Forest"), ("河边", "River"),
          ("矿洞", "Mine"), ("海滩", "Beach"), ("晶圆", "The Die"), ("捉虫", "Bug Hunt"), ("螃蟹快跑", "Crab Runner"), ("电路谜题", "Circuits"), ("沙盒", "Sandbox"))
DOOR, TALK = ("进去", "go in"), ("聊天", "talk")
ROADS = {                                                      # from: to, where the way out is, does he have to want it (Space), where he arrives
    ROOM: ((STUDIO, 7, 0, 144), (KITCHEN, 153, 0, 16)), STUDIO: ((LAB, 7, 0, 144), (ROOM, 153, 0, 16)), LAB: ((STUDIO, 153, 0, 16),),
    KITCHEN: ((ROOM, 7, 0, 144), (GARDEN, 153, 0, 76)), GARDEN: ((KITCHEN, 72, 1, 143), (FOREST, 441, 0, 14)),
    FOREST: ((GARDEN, 7, 0, 434), (RIVER, 761, 0, 14), (SHOP, 216, 1, 16)), RIVER: ((FOREST, 7, 0, 754),), SHOP: ((FOREST, 7, 0, 216),),
    BEACH: ((RIVER, 7, 0, 146),), DIE: ((LAB, 8, 0, 34),),
}
SPOTS = {                                                      # place: what the corner of the strip says there, where that is
    ROOM: {"sleep": (36, "睡觉"), "read": (67, "看书"), "look out": (104, "看窗外"), "play": (131, "玩耍"), "lamp": (147, "开关灯")},
    STUDIO: {"look at the server": (28, "看服务器"), "write code": (74, "写代码"), "coffee": (112, "喝咖啡"), "arcade": (132, "玩街机")},
    KITCHEN: {"fridge": (28, "开冰箱"), "wash up": (60, "洗碗"), "cook": (92, "做饭"), "eat": (124, "吃饭")},
    LAB: {"build something": (76, "做东西"), "oscilloscope": (106, "示波器"), "circuit puzzle": (124, "电路谜题"), "sand tank": (140, "沙盒")},
    SHOP: {"dress up": (40, "换衣服"), "have tea": (72, "喝茶"), "trade": (96, "买卖"), "magic": (145, "学魔法")},
    GARDEN: {"letters": (111, "看信"), "music": (132, "弹琴"), "pond": (376, "池塘"), "honey": (415, "采蜂蜜")},
    FOREST: {"stack stones": (319, "叠石头"), "call the owl": (456, "找猫头鹰"), "go down": (588, "下矿")},
    RIVER: {"fish": (158, "钓鱼")},
}
ARROWS, CODES = {"up": "A", "down": "B", "right": "C", "left": "D"}, {"space": 32, "x": 120, "tab": 9, "c": 99}


class Lost(Exception):
    """something is not where it should be"""


class Pilot:
    lag = 1.0                                                  # ticks from a picture until a key that answers it counts

    def __init__(self, link):
        """link.now(): ticks since some moment; link.swap(out, end): sends bytes, returns what has come, waits for that until `end` at most"""
        self.link, self.eyes, self.size = link, Eyes(), (COLS, ROWS)
        self.out, self.held, self.left, self.run, self.x = b"", set(), False, 0.0, 80.0
        self.last, self.stopped, self.px, self.sure = link.now(), 0.0, 68, True

    # ---- time
    def now(self):
        return self.link.now() - self.stopped

    def take(self, data):
        self.eyes.feed(data)

    def tick(self):
        """until the next picture is complete, or a thirtieth of a second if nothing moves"""
        frames, begin = self.eyes.frames, self.link.now()
        while True:
            out, self.out = self.out, b""
            self.take(self.link.swap(out, begin + 1))
            for q in self.eyes.asked:
                if q == "size":
                    self.eyes.told = self.size
                self.out += b"\x1b[0n" if q == "alive" else b"\x1b[?11u" if q == "keys" else b"\x1b[8;%d;%dt" % self.size[::-1]
            self.eyes.asked.clear()
            now = self.link.now()
            if self.eyes.frames != frames or now >= begin + 1:
                break
        way = "right" in self.held, "left" in self.held
        if way[0] != way[1] and self.here() is not None:       # where he should be by now; what the arrows do in a game does not count
            self.run, self.left = self.run + now - self.last, way[1]
            self.x += (now - self.last) * (1.7 if self.run > 20 else 1.06) * (1 if way[0] else -1)
        else:
            self.run = 0.0
        self.last = now

    def wait(self, n):
        end = self.now() + n
        while self.now() < end:
            self.tick()

    def until(self, test, limit):
        end = self.now() + limit
        while not test():
            if self.now() >= end:
                return False
            self.tick()
        return True

    # ---- keys and mouse
    def key(self, name, down):
        if name in ARROWS:
            self.out += b"\x1b[%s%s" % (b"" if down else b"1;1:3", ARROWS[name].encode())
        else:
            self.out += b"\x1b[%d%su" % (CODES[name], b"" if down else b";1:3")

    def hold(self, *names):
        """exactly these keys are down from now on"""
        for k in sorted(self.held - set(names)):
            self.key(k, False)
        for k in sorted(set(names) - self.held):
            self.key(k, True)
        self.held = set(names)

    def tap(self, name, n=2):
        keep = self.held
        self.hold(*keep, name)
        self.wait(n)
        self.hold(*(keep - {name}))

    def mouse(self, x, y, button=False, event=None):
        """moves the pointer to a pixel; event: "press" or "release" """
        code = 0 if event else 32 if button else 35
        self.out += b"\x1b[<%d;%d;%d%s" % (code, x + 1 + self.eyes.ox, (y >> 1) + 1 + self.eyes.oy, b"m" if event == "release" else b"M")

    # ---- what the strip says
    def here(self):
        """the place he is in, None while there is no strip or a game has it"""
        t = self.eyes.text(48, 100).strip()
        return next((i for i, names in enumerate(PLACES) if t.startswith((names[0] + " ·", names[1] + " ·"))), None)

    def game(self):
        t = self.eyes.text(48, 1, 13).strip()
        return next((i for i, names in enumerate(PLACES) if t in names), None)

    def clock(self):
        """minutes since midnight"""
        m = re.search(r"(\d\d):(\d\d)$", self.eyes.text(48, 100).strip())
        return int(m[1]) * 60 + int(m[2]) if m else None

    def hint(self):
        return self.eyes.text(49, 80, 159).strip()

    def busy(self):
        return self.eyes.text(49, 1, 2) in ("·", "✢", "✳", "✶", "✻", "✽")

    def chatting(self):
        return self.busy() and any(w in self.eyes.text(49, 2, 24) for w in ("聊天", "Chatting"))

    def number(self, row, a, b):
        m = re.search(r"\d+", self.eyes.text(row, a, b))
        return int(m[0]) if m else None

    # ---- sheets of paper on the picture
    def panel(self):
        p = self.eyes.pix
        if p(60, 92) == p(100, 92) == p(150, 92) == PAPER:
            return "talk"
        for x in (68, 4):
            if p(x + 1, 5) == p(x + 86, 5) == CRAB and p(x + 1, 58) == p(x + 86, 58) == PAPER:
                self.px = x
                return "list"
        for name, x0, y0, x1, y1, top in (("page", 31, 7, 128, 38, CRAB), ("over", 42, 26, 118, 54, CRAB), ("gauges", 57, 13, 150, 44, PAPER), ("scope", 25, 11, 134, 54, PAPER)):
            if p(x0, y0) == p(x1, y0) == top and p(x0, y1) == p(x1, y1) == PAPER:
                return name
        return None

    def more(self):
        """somebody has finished a sentence and waits for a key"""
        return "▼" in self.eyes.text(45, 146, 152)

    def entry(self, k):
        return self.eyes.text(9 + k * 4, self.px + 20, self.px + 86).strip()

    def count(self, k):
        """how many of it he has: the entry ends in x3"""
        m = re.search(r"x(\d+)$", self.entry(k))
        return int(m[1]) if m else 0

    def cursor(self):
        """number on the screen of the entry that is chosen"""
        return next((k for k in range(5) if self.eyes.paper(9 + k * 4, self.px + 21) == BUTTER), 0)

    def move(self, way, pause=5):
        """one entry further in a list"""
        was = self.cursor(), self.entry(self.cursor())
        self.tap(way)
        self.until(lambda: (self.cursor(), self.entry(self.cursor())) != was, 8)
        self.wait(pause)

    def choose(self, *names, way="down", pause=5):
        """takes the entry that begins with one of these words"""
        for _ in range(45):
            if self.entry(self.cursor()).startswith(names):
                self.tap("space")
                return
            self.move(way, pause)
        raise Lost(names[-1])

    def possible(self, k):
        """the entry is not printed in a pale colour"""
        r, c = 9 + k * 4, next((c for c in range(self.px + 20, self.px + 80) if self.eyes.text(9 + k * 4, c, c + 1).strip()), None)
        return c is not None and self.eyes.ink(r, c) == UMBER

    # ---- the title
    def title(self):
        return self.eyes.text(20, 14, 24).strip() in ("继续", "Go on")

    def dark(self):
        """no strip at all: the title, or the world is not there yet"""
        return not self.eyes.text(48).strip() and self.eyes.paper(48, 2) == INK

    def enter(self):
        """from the title into the world; only ever takes the first entry, the second one would begin a new world"""
        for _ in range(8):
            if self.title() and self.eyes.paper(20, 13) == BUTTER:
                self.tap("space")
                if self.until(lambda: self.here() is not None, 90):
                    self.wait(10)
                    return
            elif self.title():
                self.tap("up")
            self.wait(6)
        raise Lost("title")

    # ---- back to normal
    def free(self):
        return self.here() is not None and not self.busy() and not self.panel()

    def calm(self, limit=600):
        """whatever is going on comes to its end, until he stands there and does what the arrows say"""
        self.hold()
        end = self.now() + limit
        while self.now() < end:
            what = self.panel()
            if what == "talk":
                if self.more():
                    self.tap("space")
                self.wait(3)
            elif self.title():
                self.enter()
            elif what or self.busy() or self.game() is not None:
                self.tap("x")
                self.wait(8)
            elif self.here() is not None:
                self.wait(6)                                   # the strip is renewed every five ticks
                if self.free():
                    return
            else:
                self.wait(3)
        raise Lost("the world")

    # ---- ways
    def walk(self, way, stop, limit, slow=False):
        """holds an arrow until stop(); he runs if it is held for long"""
        end, step = self.now() + limit, 0
        while not stop():
            if self.now() >= end:
                self.hold()
                return False
            step += 1
            self.hold(*(() if slow and step % 18 == 0 else (way,)))
            self.tick()
        return True

    def lose_track(self):
        """he may stand anywhere: as far right as the place goes, so that the way to the left is not given up too early"""
        self.x = {GARDEN: 440.0, FOREST: 760.0, RIVER: 300.0}.get(self.here(), 150.0)
        self.sure = False

    def road(self, a, b):
        """the first door on the way from a to b"""
        seen, todo = {b}, [b]
        while todo:
            to = todo.pop(0)
            for place, doors in ROADS.items():
                if place not in seen and any(d[0] == to for d in doors):
                    if place == a:
                        return next(d for d in doors if d[0] == to)
                    seen.add(place)
                    todo.append(place)
        raise Lost("the way")

    def travel(self, place):
        """on foot, through as many doors as it takes"""
        for _ in range(16):
            here = self.here()
            if here == place:
                return
            if here is None or not self.free():
                self.calm()
                continue
            to, x, door, arrival = self.road(here, place)
            if door:
                self.reach(x, DOOR, here)
                self.hold("space")
                self.wait(2)
                self.hold()
            else:
                self.walk("left" if x < 80 else "right", lambda: self.here() not in (here, None) or self.panel(), abs(x - self.x) + 150)
            if self.until(lambda: self.here() not in (here, None), 60):
                self.x, self.sure = (float(arrival), True) if self.here() == to else (80.0, False)
        self.hold()
        raise Lost(PLACES[place][1])

    def reach(self, x, names, place):
        """walks until the strip offers this; whoever stands in the way is passed again and again"""
        for n in range(9):
            if self.here() != place:
                self.travel(place)
            if self.hint() in names:
                return
            if not self.sure:                                  # first to the left, until it is there or the place ends
                was = self.x
                self.walk("left", lambda: self.hint() in names or self.here() != place or self.x < 10 or self.panel(), was + 60)
                if self.panel():                               # somebody has something to say: listen, then go on looking
                    self.calm()
                    continue
                self.sure = True
                if self.hint() in names:
                    self.x = float(x)
                    return
                if self.here() == place:
                    self.x = 10.0
                    self.walk("right", lambda: self.x > 24, 40)
                continue
            right = x > self.x
            self.walk("right" if right else "left", lambda: self.hint() in names or self.here() != place or (self.x - x if right else x - self.x) > 14 or self.panel(), abs(x - self.x) + 60, n > 0)
            if self.hint() in names:
                return
            if self.panel():
                self.calm()
            elif n > 3:
                self.hold()
                self.wait(20)
        self.hold()
        raise Lost(names[-1])

    def do(self, place, what, begun, limit=70):
        """goes to a spot and does what there is to do; begun() tells that it has worked"""
        x, zh = SPOTS[place][what]
        for _ in range(3):
            self.travel(place)
            self.reach(x, (zh, what), place)
            self.hold("space")                                 # he goes the last steps by himself
            self.wait(2)
            self.hold()
            self.x = float(x)
            if self.until(lambda: self.chatting() or begun(), limit) and not self.chatting():
                return
            self.calm()                                        # a neighbour has come between, and he talks to them instead
        raise Lost(what)

    def through(self, limit):
        """lets him finish what he does; answers if somebody talks"""
        end = self.now() + limit
        while self.now() < end:
            if self.panel() == "talk":
                self.listen()
            elif self.panel() == "list" and self.chatting():
                self.tap("x")
                self.wait(8)
            elif self.free():
                self.wait(6)
                if self.free():
                    return True
            else:
                self.tick()
        return False

    def listen(self, pages=6):
        """leaves time to read, then goes on"""
        while self.panel() == "talk" and pages:
            if not self.until(self.more, 200):
                break
            words = sum(len(self.eyes.text(r, 57, 150).strip()) for r in range(38, 45))
            self.wait(min(35 + words, 110))
            self.tap("space")
            self.wait(4)
            pages -= 1

    # ---- the menu
    def menu(self):
        for _ in range(4):
            if self.panel() == "list":
                return
            self.tap("tab")
            if not self.until(lambda: self.panel(), 40) or self.panel() != "list":
                self.calm()                                    # somebody has begun to talk just then
        raise Lost("menu")

    def back(self, n=1):
        for _ in range(n):
            self.tap("x")
            self.wait(5)

    def to_title(self):
        self.menu()
        self.wait(6)
        self.choose("回到标题", "Title", way="up")
        if not self.until(self.dark, 60):
            raise Lost("title")

    # ------------------------------------------------------------------------------------------------------------------- mini games
    def leave_game(self, look=50):
        """reads the result, then has had enough"""
        self.hold()
        if self.panel() != "over":
            self.tap("x")
            self.until(lambda: self.panel() == "over" or self.game() is None, 60)
        if self.panel() == "over":
            self.wait(30 + look)                               # it takes no keys for a moment
            self.tap("x")
        if not self.until(lambda: self.here() is not None, 90):
            self.calm()
        self.wait(10)

    def timing(self):
        """stops the marker in the gold of a bar"""
        def marker():
            return next((c for c in range(44) if self.eyes.paper(11, 58 + c) == BUTTER), None)
        self.until(lambda: self.panel() is None, 60)           # the list marks its entry in the same colour and in the same row
        if not self.until(lambda: marker() is not None, 200):
            return False
        was, end = marker(), self.now() + 300
        while self.now() < end:
            self.tick()
            k = marker()
            if k is None:
                return False
            if k == was:                                       # no new picture yet
                continue
            way = 2 if k > was else -2
            if abs(k + way * self.lag - 31) <= 1:
                self.tap("space")
                return True
            was = k
        return False

    def lumps(self, colours, ys, a, b, least=2, gap=3):
        """things of these colours in some rows of pixels, from left to right: first and last column"""
        out = []
        for x in range(a, b):
            if sum(self.eyes.pix(x, y) in colours for y in ys) >= least:
                if out and x - out[-1][1] <= gap:
                    out[-1][1] = x
                else:
                    out.append([x, x])
        return out

    def him(self):
        """where he stands in the picture: his middle, and the row of pixels below his feet"""
        rows = [y for y in range(96) if sum(self.eyes.pix(x, y) == CRAB for x in range(0, COLS, 2)) > 3]
        cols = [x for x in range(COLS) if sum(self.eyes.pix(x, y) == CRAB for y in rows[::2]) > 1]
        return ((cols[0] + cols[-1]) // 2, rows[-1] + 1) if cols else None

    def mine(self, ticks):
        """Silicon Miner: digs towards what glitters beside him, else down, and along where the rock does not give way or the lava comes near"""
        end, t, deep, along, since = self.now() + ticks, 0, 0, self.now() + 70, self.now()
        way = "right"
        while self.game() == MINE and self.now() < end and not self.panel():
            now, m = self.now(), self.number(48, 50, 66)
            if m != deep or way != "down":
                deep, since = m, now
            elif now - since > 26:                             # bedrock below him
                along = now + 45
            at = self.him() if t % 4 == 0 else None
            if at:
                x, y = at
                if sum(self.eyes.pix(a, b) == GLOW_R for b in range(y, min(96, y + 24), 2) for a in range(2, 158, 2)) > 40:
                    break                                      # he has fallen deeper than he wanted to
                ores = [(a + b) / 2 - x for a, b in self.lumps((CRAB_M, AZURE, WHITE, LEMON, GOLD, GLOW_R, GLOW_C), range(max(0, y - 15), min(96, y)), max(1, x - 60), min(159, x + 60), 2, 2)]
                ores = [d for d in ores if abs(d) > 15]        # nearer than that is his own shadow, or already under the pick
                down = "down" if (m or 0) < 33 else "right"    # the lava stands at 44 metres
                way = "right" if now < along else down if not ores else "right" if min(ores, key=abs) > 0 else "left"
            self.hold("space", way)
            self.tick()
            t += 1
        self.hold()

    def runner(self, ticks):
        """Crab Runner: over what stands, under what flies. He runs at x = 44, everything else comes to him"""
        start, ready, up, duck = self.now(), 0.0, 0.0, 0.0
        while self.game() == RUNNER and self.panel() != "over" and self.now() - start < ticks:
            now = self.now()
            v = min(66 + (now - start) / 16, 150) / 32         # pixels per tick
            jump = False
            hole = next((x for x in range(45, 90) if self.eyes.pix(x, 84) in self.SKY), None)
            if hole is not None and hole - 44 <= 10 + self.lag * v:
                jump = True
            for colours, ys, more in ((self.GREENS, range(70, 80, 2), 0), ((BARK, WOOD, OAK), range(66, 80, 2), 0), ((SLATE, STEEL, SILVER, FOG), range(73, 80, 2), 48)):
                for a, b in self.lumps(colours, ys, 54, 150):
                    if b - a < 2:
                        continue
                    if colours == self.GREENS and all(self.eyes.pix((a + b) // 2 + i, 67) not in self.GREENS for i in (-2, -1, 0, 1)):
                        more = 18                              # not tall enough for a cactus: a bug, and it comes
                    if ((a + b) / 2 - 44) / (v + more / 32) < 12.5 + self.lag:
                        jump = True
            for a, b in self.lumps((GRAPE, LILAC, PLUM), range(64, 72, 2), 54, 150):
                if (a + b) / 2 - 44 < 40 + 4 * self.lag:
                    duck = now + ((a + b) / 2 - 44 + 18) / (v + 26 / 32)
            if jump and now >= ready and now >= duck:
                up, ready = now + 13, now + 24
            self.hold(*(["up"] if now < up else []), *(["down"] if now < duck and now >= up else []))
            self.tick()
        self.hold()

    SKY = frozenset(range(48, 56))
    GREENS = frozenset((MOSS, SAGE, LEAF))

    def me(self, ys=range(66, 80, 2)):
        """the middle of him, by his colour"""
        xs = [x for x in range(COLS) if sum(self.eyes.pix(x, y) in (CRAB, CRAB_M) for y in ys) >= 3]
        return sum(xs) / len(xs) if xs else None

    def bugs(self, ticks):
        """Bug Hunt: waits on the side from which the next bug comes, strikes when it is in reach"""
        start, cool, x = self.now(), 0.0, 60.0
        while self.game() == BUGS and self.panel() != "over" and self.now() - start < ticks:
            now = self.now()
            x = self.me() or x
            floor, middle, top = ([(a + b) / 2 for a, b in self.lumps((SAGE, LEAF), ys, 2, 158, 2, 4) if b - a > 5] for ys in (range(62, 80), range(46, 56), range(22, 32)))      # floor: also those that are falling
            above = sorted(middle, key=lambda b: -abs(b - 80) if abs(b - 80) < 24 else abs(b - 80)) or top              # who comes down next?
            keys = []
            if floor:
                d = min(floor, key=lambda b: abs(b - 80)) - x
                if -6 < (-d if self.left else d) < 26:
                    if now >= cool:
                        keys, cool = ["space"], now + 14
                else:
                    keys = ["right" if d > 0 else "left"]
            elif above:
                stay = 100 if above[0] > 80 else 60
                if abs(x - stay) > 5:
                    keys = ["right" if stay > x else "left"]
            self.hold(*keys)
            self.tick()
        self.hold()

    # ---- the circuit puzzle, read from the picture
    LIVE, DEAD = (GOLD, LEMON, OCHRE), (STEEL, SILVER, SLATE)

    def cell(self, cx, cy):
        """one piece as wires.py wants it: arms, kind, switched on or with a ring"""
        def at(sx, sy):
            return self.eyes.pix(cx * 16 - 8 + sx, cy * 16 - 8 + sy)
        wire = self.LIVE + self.DEAD
        arms = sum((at(*p) in wire) << d for d, p in enumerate(((8, 1), (15, 8), (8, 14), (0, 8))))
        top, k, flag = at(8, 3), wires.WIRE, 0
        if top in (SLATE, GLOW_Y):
            k = wires.LAMP
        elif top == INK:
            c = at(5, 4)
            if c == FOG:
                k, flag = wires.SWITCH, at(9, 8) == GLOW_Y
            elif c == OCHRE:
                k = wires.BATTERY
            elif c == STEEL:
                k = wires.AND if at(6, 5) == WHITE else wires.OR if at(3, 5) == WHITE else wires.XOR
                flag, arms = at(14, 7) == INK, 2
        return arms | k << 4 | flag << 7

    def board(self, skip=()):
        """all pieces that he does not cover"""
        return {(x, y): self.cell(x, y) for y in range(1, 6) for x in range(1, 10) if not (y > 3 and any(abs(x - s) < 2 for s in skip))}

    def circuit(self, boards, ticks, pace=2):
        """solves boards and turns the pieces one by one; returns how many it has lit"""
        x, y, done, end = 5, 3, 0, self.now() + ticks

        def step(way):
            nonlocal x, y
            self.tap(way)
            self.wait(pace - 1)
            x, y = x + (way == "right") - (way == "left"), y + (way == "down") - (way == "up")
        while done < boards and self.now() < end:
            nr = self.number(48, 20, 40)
            self.wait(8)
            seen = self.board((x,))
            away = "left" if x > 5 else "right"
            for _ in range(4):                                 # he stands before the lowest row: let him go aside
                step(away)
            self.wait(12)
            seen.update(self.board((x,)))
            cells = [wires.BORDER << 4] * wires.N
            for (cx, cy), c in seen.items():
                cells[cy * 11 + cx] = c
            arms, ways = wires.solve(cells)
            if not ways:
                raise Lost("a way to light the lamps")
            todo = {}
            for i, c in enumerate(cells):
                k = c >> 4 & 7
                n = next(n for n in range(4) if wires.turn(c & 15, n) == arms[i]) if k in (wires.WIRE, wires.LAMP) else (i in ways[0]) != bool(c & 0x80) if k == wires.SWITCH else 0
                if n:
                    todo[i] = int(n)
            while todo and self.now() < end:
                i = min(todo, key=lambda i: abs(i % 11 - x) + abs(i // 11 - y))
                while (x, y) != (i % 11, i // 11):
                    step("right" if i % 11 > x else "left" if i % 11 < x else "down" if i // 11 > y else "up")
                for _ in range(todo.pop(i)):
                    self.tap("space")
                    self.wait(pace)
            if self.until(lambda: self.number(48, 20, 40) != nr, 90):
                done += 1
                x, y = min(max(x, 1), 9), min(max(y, 1), 5)
        return done

    # ---- fishing
    ALERT = ("###", "###", "###", "###", "###", ".#.", "...", "###", "###")

    def bite(self):
        """the sign over his head: something pulls at the line"""
        rows = [sum((self.eyes.pix(x, y) == CRAB) << x for x in range(COLS)) for y in range(16, 78)]                 # a bit for each pixel of his colour
        want = {"###": lambda m: m & m >> 1 & m >> 2, ".#.": lambda m: ~m & m >> 1 & ~(m >> 2), "...": lambda m: ~(m | m >> 1 | m >> 2) & (1 << COLS - 2) - 1}
        for y in range(len(rows) - len(self.ALERT) + 1):
            found = -1
            for j, r in enumerate(self.ALERT):
                found &= want[r](rows[y + j])
            if found:
                return True
        return False

    def fish(self, patience):
        """from the throw to the catch; False if nothing has bitten"""
        self.timing()
        if not self.until(self.bite, patience):
            self.tap("space")
            return False
        self.tap("space", 0)                                   # no longer than that: with some fish the line snaps at once if the first pull is answered
        self.wait(19)
        end = self.now() + 700
        while self.busy() and self.now() < end:
            meter = sum(self.eyes.text(11, 58 + c, 59 + c) == "█" for c in range(44))
            if meter > 24:
                self.hold()
            elif meter < 15 and self.eyes.text(11, 58, 102).strip():
                self.hold("space")
            self.tick()
            if not self.eyes.text(11, 58, 102).strip("█░"):
                continue
            break                                              # the bar is gone: he has it, or it has him
        self.hold()
        return True
