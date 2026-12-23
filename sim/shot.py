#!/usr/bin/env python3
"""Draws the screen dumps of clawd_sim as PNG or GIF. Needs Pillow and a CJK font for text (runs on the simulation host).
   python3 sim/shot.py shot FILE.png SCALE | gif FILE.gif STEP SCALE        reads FILE.png.scr, removes it"""
import os
import struct
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/System/Library/Fonts/PingFang.ttc"]
SYMBOLS = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/System/Library/Fonts/Menlo.ttc"]


def font(size):
    for f in FONTS:
        if os.path.exists(f):
            for i in range(9, -1, -1):                       # the mono faces of the collection come last
                try:
                    t = ImageFont.truetype(f, size, index=i)
                    if "Mono" in t.getname()[0] and "SC" in t.getname()[0]:
                        return t
                except OSError:
                    pass
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()


def symbols(size):                                          # half as wide as the ideographs
    for f in SYMBOLS:
        if os.path.exists(f):
            return ImageFont.truetype(f, round(size / 2 / .602))
    return font(size)


def has(f, ch, known={}):
    if ch not in known:
        known[ch] = bytes(f.getmask(ch)) != bytes(f.getmask("\U000FFFFE"))
    return known[ch]


def frames(path):
    d, i = open(path, "rb").read(), 0
    while i < len(d):
        w, h = struct.unpack_from("<HH", d, i)
        i += 4
        yield w, h, struct.unpack_from(f"<{w * h * 3}I", d, i)
        i += w * h * 12


def draw(w, h, q, s, f, g):
    rgb = lambda v: (v >> 16 & 255, v >> 8 & 255, v & 255)
    base = Image.new("RGB", (w, h * 2))
    px = base.load()
    text = []
    for r in range(h):
        for c in range(w):
            k, a, b = q[(r * w + c) * 3:(r * w + c) * 3 + 3]
            if k >> 24 == 0:
                px[c, r * 2], px[c, r * 2 + 1] = rgb(a), rgb(b)
            elif k >> 24 == 1:
                px[c, r * 2] = px[c, r * 2 + 1] = rgb(b)
                text.append((c, r, k & 0xFFFFFF, rgb(a), rgb(b)))
            else:
                px[c, r * 2] = px[c, r * 2 + 1] = px[c - 1, r * 2]
    im = base.resize((w * s, h * 2 * s), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    for c, r, ch, fg, _ in text:
        t, wide = chr(ch), c + 1 < w and q[(r * w + c + 1) * 3] >> 24 == 2
        o, like = (f, "国") if has(f, t) and (wide or f.getlength(t) < s * 1.3) else (g, "H")
        top, bottom = o.getbbox(like)[1::2]
        dr.text((c * s, r * 2 * s + (2 * s - bottom - top) // 2), t, font=o, fill=fg)
    return im


def main(a):
    path, s = a[1], int(a[-1])
    f, g = font(2 * s), symbols(2 * s)
    ims = [draw(*x, s, f, g) for x in frames(path + ".scr")]
    if a[0] == "gif":
        ims = [i.quantize(255, dither=Image.NONE) for i in ims]
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=max(20, int(a[2]) * 1000 // 30), loop=0, optimize=False)
    else:
        ims[0].save(path)
    os.remove(path + ".scr")


if __name__ == "__main__":
    main(sys.argv[1:])
