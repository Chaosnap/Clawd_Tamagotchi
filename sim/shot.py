#!/usr/bin/env python3
"""Draws the screen dumps of clawd_sim as PNG or GIF. Needs Pillow and a CJK font for text (runs on the simulation host).
   python3 sim/shot.py shot FILE.png SCALE | gif FILE.gif STEP SCALE        reads FILE.png.scr, removes it"""
import os
import struct
import sys

from PIL import Image, ImageDraw, ImageFont

FONTS = ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/System/Library/Fonts/PingFang.ttc"]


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


def frames(path):
    d, i = open(path, "rb").read(), 0
    while i < len(d):
        w, h = struct.unpack_from("<HH", d, i)
        i += 4
        yield w, h, struct.unpack_from(f"<{w * h * 3}I", d, i)
        i += w * h * 12


def draw(w, h, q, s, f):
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
        dr.text((c * s, r * 2 * s - s * 2 // 5), chr(ch), font=f, fill=fg)
    return im


def main(a):
    path, s = a[1], int(a[-1])
    f = font(2 * s)
    ims = [draw(*x, s, f) for x in frames(path + ".scr")]
    if a[0] == "gif":
        ims = [i.quantize(255, dither=Image.NONE) for i in ims]
        ims[0].save(path, save_all=True, append_images=ims[1:], duration=max(20, int(a[2]) * 1000 // 30), loop=0, optimize=False)
    else:
        ims[0].save(path)
    os.remove(path + ".scr")


if __name__ == "__main__":
    main(sys.argv[1:])
