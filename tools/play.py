#!/usr/bin/env python3
"""Connects this terminal with the board. Bytes in, bytes out, nothing else: the game, the picture and the ANSI codes come from the FPGA.

    python3 tools/play.py                      finds the board and plays in this window (Ctrl-Q leaves, the world goes on)
    python3 tools/play.py --window             opens a kitty window of the right size for it
    python3 tools/play.py /dev/cu.usbserial-1 --baud 1000000

Without this script any raw terminal program does, for example   tio -b 2000000 /dev/cu.usbserial-...   ; press Return once.
"""
import argparse
import fcntl
import glob
import os
import queue
import re
import select
import signal
import struct
import sys
import termios
import threading
import time
import tty

COLS, ROWS = 160, 50
RATES = [2000000, 3000000, 1000000, 921600, 460800, 230400, 115200]
IOSSIOSPEED = 0x80085402                                       # macOS: any rate, not only those of termios
QUIT = re.compile(rb"\x11|\x1b\[(?:113|99)(?::\d*)*;(\d+)(?::1)?u|\x03")     # Ctrl-Q or Ctrl-C, plain or in kitty's protocol
RESTORE = b"\x1b[0m\x1b[=0;1u\x1b[?2026l\x1b[?2048l\x1b[?1004l\x1b[?1006l\x1b[?1003l\x1b[?7h\x1b[?25h\x1b]104\x1b\\\x1b[?1049l"
XOFF, HOLD, PAUSE = b"\x13", 24576, 0.05                       # the board waits up to 100 ms after an XOFF, then it goes on by itself


def find():
    """the USB chip of the board has two channels, the second one is the serial line"""
    found = sorted(glob.glob("/dev/serial/by-id/*Digilent*-if01*")) or sorted(glob.glob("/dev/cu.usbserial*")) or sorted(glob.glob("/dev/ttyUSB*"))
    if not found:
        sys.exit("No board found (looked for /dev/cu.usbserial* and /dev/ttyUSB*). Is the USB cable in?")
    return found[-1]


def set_rate(fd, rate):
    """raw, 8N1, no flow control by the driver"""
    a = termios.tcgetattr(fd)
    a[0], a[1], a[3] = termios.IGNBRK, 0, 0
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL        # without HUPCL: leaving does not pull the line that can reset the board
    a[4] = a[5] = getattr(termios, f"B{rate}", termios.B115200)
    a[6][termios.VMIN], a[6][termios.VTIME] = 0, 0
    termios.tcsetattr(fd, termios.TCSANOW, a)
    if sys.platform == "darwin":
        fcntl.ioctl(fd, IOSSIOSPEED, struct.pack("Q", rate))


def drain(fd, seconds):
    data, end = b"", time.time() + seconds
    while time.time() < end:
        if select.select([fd], [], [], 0.02)[0]:
            try:
                data += os.read(fd, 65536)
            except BlockingIOError:
                pass
    return data


def call(fd, rates):
    """knocks with Return until the board answers in clear text; the board finds the rate by itself"""
    for rate in rates:
        try:
            set_rate(fd, rate)
        except OSError:
            continue                                           # the driver cannot do this one
        drain(fd, 0.05)
        for _ in range(4):
            os.write(fd, b"\r")
            data = drain(fd, 0.25)
            if b"\x1b[" in data:
                return rate, data
    return None, b""


class Painter(threading.Thread):
    """writes to the terminal, however slow that is; `shown` counts the bytes of the board"""
    def __init__(self):
        super().__init__(daemon=True)
        self.queue, self.shown = queue.SimpleQueue(), 0
        self.start()

    def put(self, data, own=False):                            # own: these bytes do not come from the board
        self.queue.put((data, own))

    def run(self):
        while True:
            data, own = self.queue.get()
            if data is None:
                return
            while data:
                n = os.write(1, data)
                data = data[n:]
                self.shown += 0 if own else n

    def close(self):
        self.put(None)
        self.join(2)


def bridge(fd, first):
    """copies both ways until Ctrl-Q; a slow terminal makes the board wait instead of losing bytes"""
    out, got, again, leaving = Painter(), len(first), 0.0, 0.0
    out.put(first)
    while not leaving or time.time() < leaving:
        for f in select.select([fd, 0], [], [], 0.03)[0]:
            data = os.read(f, 65536)
            if not data:
                raise ConnectionError
            if f == fd:
                got += len(data)
                out.put(data)
                continue
            m = QUIT.search(data)
            if m and not leaving and (m[1] is None or int(m[1]) - 1 & 4):
                leaving = time.time() + 0.4                    # the board says good-bye and puts the terminal in order
                data = b"\x1b[113;5u"                          # not the plain code: a board that waits would take it for XON
            os.write(fd, data)
        if got - out.shown > HOLD and time.time() > again and not leaving:      # never an XON: it has the code of Ctrl-Q, and would be one if the board has gone on already
            os.write(fd, XOFF)
            again = time.time() + PAUSE
    out.close()


def options(doc):
    p = argparse.ArgumentParser(description=doc.split("\n")[0])
    p.add_argument("--baud", type=int, default=0, help="only this rate (default: 2 000 000, then others)")
    p.add_argument("--window", action="store_true", help="in a new kitty window of the right size")
    p.add_argument("--size", type=float, default=9, help="font size of that window")
    p.add_argument("--stay", action="store_true", help=argparse.SUPPRESS)
    return p


def window(script, rows, size, args):
    """goes on in a kitty window of its own; kitty.conf stays as it is"""
    kitty = next((k for k in ("/Applications/kitty.app/Contents/MacOS/kitty", "/usr/bin/kitty", "/usr/local/bin/kitty", "/opt/homebrew/bin/kitty") if os.path.exists(k)), "kitty")
    opts = [f"font_size={size}", "remember_window_size=no", f"initial_window_width={COLS}c", f"initial_window_height={rows}c", "window_padding_width=0", "window_margin_width=0", "placement_strategy=center",
            "background_opacity=1"]
    os.execvp(kitty, [kitty, *(x for o in opts for x in ("-o", o)), sys.executable, os.path.abspath(script), "--stay", *args])


def room(rows):
    """waits until the picture fits into the window"""
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        sys.exit("This needs a terminal.")
    cols, have = os.get_terminal_size()
    if cols < COLS or have < rows:
        print(f"This window has {cols} x {have} cells, the world has {COLS} x {rows}: make the letters smaller or the window larger (kitty: Cmd and -).")
        print("Waiting ... (Return: go on anyway)")
        while (cols < COLS or have < rows) and not select.select([0], [], [], 0.2)[0]:
            cols, have = os.get_terminal_size()


def connect(device, baud):
    """opens the line to the board; returns it, its rate and the first bytes"""
    device = device or find()
    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f"{device} is in use by another program.")
    print(f"Calling {device} ...", flush=True)
    rate, first = call(fd, [baud] if baud else RATES)
    if not rate:
        sys.exit("The board does not answer. Is the bitstream loaded (the DONE lamp is on)? Is this the right device?")
    return fd, rate, first


def on_stage(work):
    """runs work() while the terminal belongs to the board, then puts the terminal in order; returns 1 if the line has broken"""
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, lambda *_: sys.exit(1))
    old = termios.tcgetattr(0)
    try:
        tty.setraw(0)
        work()
    except (OSError, ConnectionError):
        return 1
    finally:
        os.write(1, RESTORE)
        termios.tcsetattr(0, termios.TCSAFLUSH, old)
    return 0


def main():
    p = options(__doc__)
    p.add_argument("device", nargs="?", help="serial device, found by itself if left out")
    a = p.parse_args()
    if a.window:
        window(__file__, ROWS, a.size, ([a.device] if a.device else []) + (["--baud", str(a.baud)] if a.baud else []))
    room(ROWS)
    fd, rate, first = connect(a.device, a.baud)
    lost = on_stage(lambda: bridge(fd, first))
    print("The line to the board is gone." if lost else f"Left the world at {rate} baud. It goes on without you.")
    return lost


def run(main=main):
    try:
        end = main()
    except KeyboardInterrupt:
        end = 130
    except SystemExit as e:
        end = e.code
    if end and "--stay" in sys.argv:                          # a window of its own would be gone before anybody can read why
        print(end if isinstance(end, str) else "", "\n\nReturn closes this window.", flush=True)
        sys.stdin.readline()
        end = 1
    return end


if __name__ == "__main__":
    sys.exit(run())
