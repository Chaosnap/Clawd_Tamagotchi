"""The 64 base colours of CLAWD.OS. The index is part of the hardware contract for
INK (0), WHITE (47), SKY0..4 (48..52), HILLF (53), HILLN (54) and STAR (55)."""

_TABLE = [
    # night to paper: outlines, wood, walls, cream
    ("INK", "1c1622"), ("NIGHT", "2a2438"), ("DUSK", "40364e"), ("UMBER", "4a2e2c"),
    ("BARK", "6b4233"), ("WOOD", "8f5b3c"), ("OAK", "b57d4d"), ("TAN", "d3a468"),
    ("SAND", "e8c98f"), ("CREAM", "f5e6c2"), ("PAPER", "fff7e4"),
    # the crab; CRAB is the colour of the reference drawing
    ("CRAB_D", "8c3f32"), ("CRAB_M", "b95c43"), ("CRAB", "d97857"), ("CRAB_L", "ec9f7c"), ("CRAB_H", "f9cba8"),
    # reds
    ("WINE", "6a2738"), ("RED", "b8403e"), ("ROSE", "e0736a"), ("BLUSH", "f4a89a"),
    # yellows
    ("OCHRE", "a8742a"), ("GOLD", "dba53a"), ("LEMON", "f6d566"), ("BUTTER", "fcefa6"),
    # muted greens
    ("PINE", "22352f"), ("FOREST", "34503f"), ("MOSS", "4f6c4b"), ("SAGE", "74905c"),
    ("LEAF", "9fb472"), ("MINT", "cbd89c"),
    # sea
    ("DEEP", "1d3748"), ("SEA", "2b586c"), ("TEAL", "40828c"), ("FOAM", "7ab6b0"), ("ICE", "c0e2da"),
    # blues
    ("NAVY", "272e52"), ("BLUE", "415488"), ("AZURE", "6b8abf"), ("PALE", "a6c1e0"),
    # purples
    ("PLUM", "4f2e57"), ("GRAPE", "7a4c7a"), ("LILAC", "b487ae"),
    # greys
    ("COAL", "2e2d38"), ("SLATE", "4d4c5b"), ("STEEL", "777786"), ("SILVER", "a7a7b1"), ("FOG", "d6d4d1"),
    ("WHITE", "ffffff"),
    # run-time colours: daytime defaults, rewritten by the sky script
    ("SKY0", "4f7fb8"), ("SKY1", "6f9bc8"), ("SKY2", "95b8d4"), ("SKY3", "bcd2da"), ("SKY4", "e6e2cf"),
    ("HILLF", "86a0a0"), ("HILLN", "5b7d62"), ("STAR", "4f7fb8"),
    # water, animated by colour cycling
    ("WAT0", "2f6478"), ("WAT1", "3b7888"), ("WAT2", "4f9199"), ("WAT3", "78b2ae"),
    # glowing colours: LEDs, fire, screens, neon
    ("GLOW_R", "ff5a48"), ("GLOW_Y", "ffd45c"), ("GLOW_G", "6be08a"), ("GLOW_C", "62d8f0"),
]

assert len(_TABLE) == 64
NAMES = [n for n, _ in _TABLE]
RGB = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for _, h in _TABLE]
INDEX = {n: i for i, n in enumerate(NAMES)}
globals().update(INDEX)

# Colours that ignore ambient light
UNLIT = set(range(47, 56)) | set(range(60, 64))
