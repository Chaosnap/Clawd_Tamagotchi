#!/usr/bin/env python3
"""tools/play.py between a model of the board and terminals of different speed: no byte is lost, a slow terminal makes the board wait, nothing but
Ctrl-Q ends the connection, and an error stays readable in a window of its own. Needs neither a board nor a window."""
import fcntl
import os
import pty
import select
import struct
import sys
import termios
import threading
import time
import tty

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
sys.dont_write_bytecode = True
import play                                                  # noqa: E402


class Board(threading.Thread):
    """the side of uart_phy: answers Return, sends numbered lines at 2 Mbaud, waits at most 100 ms after XOFF; Ctrl-Q says good-bye"""
    def __init__(self, fd):
        super().__init__(daemon=True)
        self.fd, self.sent, self.on, self.pause, self.xoffs, self.quits, self.quit_at, self.keys, self.stop = fd, bytearray(), False, 0.0, 0, 0, 0.0, b"", False

    def run(self):
        n, t = 0, time.time()
        while not self.stop:
            if select.select([self.fd], [], [], 0.001)[0]:
                for c in os.read(self.fd, 4096):
                    now = time.time()
                    if c == 0x13:
                        self.pause, self.xoffs = now + 0.1, self.xoffs + 1
                    elif c == 0x11 and now >= self.pause:
                        self.quits, self.quit_at, self.on = self.quits + 1, now, False
                    else:
                        self.pause = 0.0
                        self.keys += bytes([c])
                        if self.keys.endswith(b"\x1b[113;5u"):
                            self.keys = self.keys[:-8]
                            self.quits, self.quit_at, self.on = self.quits + 1, now, False
                        if c == 13 and not self.on and not self.quits:
                            self.on, t = True, now
            now = time.time()
            if not self.on or now < self.pause:
                t = now
                continue
            while t < now and self.on:                        # 200 bytes in a millisecond
                line = f"\x1b[{n % 48 + 1};1H{n:08}".encode().ljust(200, b".")
                n, t = n + 1, t + 0.001
                self.sent += line
                while line:
                    if select.select([], [self.fd], [], 0.5)[1]:
                        line = line[os.write(self.fd, line):]
                    elif self.stop:
                        return


def session(speed, seconds, still):
    """plays for some seconds in a terminal that reads `speed` bytes a second (0: as fast as it can) and stands still for a while in between, as when its
    window is moved; returns the board and what the terminal has shown"""
    board_fd, dev = pty.openpty()
    tty.setraw(dev)
    os.set_blocking(board_fd, False)
    b = Board(board_fd)
    pid, term = pty.fork()
    if not pid:
        play.set_rate = lambda fd, rate: None                 # a pseudo terminal has no rate
        play.find = lambda: os.ttyname(dev)
        sys.argv = ["play.py"]
        while os.get_terminal_size() != (160, 50):
            time.sleep(0.01)
        os._exit(play.run() or 0)
    fcntl.ioctl(term, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))
    b.start()
    shown, start, key, bye = bytearray(), time.time(), False, False
    while True:
        now = time.time() - start
        if now > seconds / 2 and not key:
            key = os.write(term, b"d") == 1
        if now > seconds and not bye:
            bye = os.write(term, b"\x1b[113;5u") > 0           # Ctrl-Q in kitty's protocol
        if 1 < now < 1 + still:
            time.sleep(0.02)
            continue
        if select.select([term], [], [], 0.05)[0]:
            try:
                data = os.read(term, 4096)
            except OSError:
                break
            if not data:
                break
            shown += data
            if speed and not bye:
                time.sleep(len(data) / speed)
        if now > seconds + 20:
            break
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) if hasattr(os, "waitstatus_to_exitcode") else os.waitpid(pid, 0)[1] >> 8
    b.stop = True
    b.join(2)
    os.close(dev)
    return b, bytes(shown), code, start + seconds


def check(name, speed, seconds, slow, still=0):
    b, shown, code, end = session(speed, seconds, still)
    a = shown.find(b.sent[:200])
    whole = a >= 0 and shown[a:a + len(b.sent)] == bytes(b.sent)
    wrong = [w for w, bad in (("bytes are missing", not whole), ("the board never had to wait", slow and not b.xoffs), ("the board had to wait", not slow and b.xoffs > 5), ("the key did not arrive", b.keys[-1:] != b"d"),
                              (f"{b.quits} times Ctrl-Q", b.quits != 1), ("the connection ended too early", b.quit_at < end - 0.1), (f"exit code {code}", code),
                              ("the terminal was not put in order", play.RESTORE not in shown[-600:])) if bad]
    print(f"{'FAIL' if wrong else 'ok  '} {name}: {len(b.sent) / seconds / 1000:.0f} KB/s, {b.xoffs} pauses {wrong or ''}")
    return not wrong


def error_stays():
    """no board: the window that play.py has opened for itself keeps the message until Return"""
    pid, term = pty.fork()
    if not pid:
        play.find = lambda: sys.exit("No board found")
        sys.argv = ["play.py", "--stay"]
        while os.get_terminal_size() != (160, 50):
            time.sleep(0.01)
        os._exit(play.run() or 0)
    fcntl.ioctl(term, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))
    text, end = b"", time.time() + 5
    while b"Return closes" not in text and time.time() < end:
        if select.select([term], [], [], 0.1)[0]:
            text += os.read(term, 4096)
    time.sleep(0.3)
    alive = os.waitpid(pid, os.WNOHANG)[0] == 0
    os.write(term, b"\r")
    code = os.waitpid(pid, 0)[1] >> 8 if alive else -1
    ok = alive and code == 1 and b"No board found" in text
    print(f"{'ok  ' if ok else 'FAIL'} an error stays on the screen until Return")
    return ok


if __name__ == "__main__":
    good = [check("fast terminal", 0, 3, False), check("terminal with half the speed of the line", 100000, 5, True), check("very slow terminal", 30000, 5, True),
            check("terminal that stands still for a second, then catches up", 400000, 5, True, 1), error_stays()]
    print("PASS" if all(good) else "FAIL")
    sys.exit(not all(good))
