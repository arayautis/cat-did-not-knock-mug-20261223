#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

A pure-stdlib flat illustration rendered at 2x and downscaled for
anti-aliasing. Writes a 1024x1024 PNG to /output/entry.png.

The gag, readable at a glance: an orange tabby sits bolt upright beside a
freshly tipped mug, halo tilted, eyes sliding away from the scene, one paw
still raised with coffee dripping off it, and a trail of paw prints in the
spill leading straight back to the cat. A sticky note on the wall keeps
score: MUG #3 THIS WEEK.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
rows = [bytearray(W * 3) for _ in range(H)]


def C(hexstr):
    return bytes((int(hexstr[0:2], 16), int(hexstr[2:4], 16),
                  int(hexstr[4:6], 16)))


# palette
WALL_TOP, WALL_BOT = C("f9ecd4"), C("f2d7ae")
TILE, TILE_LINE = C("bfe0d8"), C("9fc9bd")
TABLE, TABLE_DARK, TABLE_LINE = C("b57e4e"), C("9a683c"), C("8a5a32")
SHADOW = C("96683e")
CAT, CAT_DARK, CAT_DEEP = C("f09a3e"), C("d97c26"), C("b95f16")
CREAM, PINK, NOSE = C("fff3dd"), C("f6b8a0"), C("d96a5f")
INK, EYE_WHITE = C("33241a"), C("ffffff")
GOLD, GOLD_LIGHT = C("f2c94c"), C("ffe08a")
MUG, MUG_DARK, MUG_BAND = C("2e8f86"), C("20746c"), C("f6e7c8")
COFFEE, COFFEE_DARK, COFFEE_LIGHT = C("6b3a1e"), C("4c2712"), C("9c6238")
NOTE, NOTE_EDGE = C("ffe27a"), C("eec94f")
STEAM = C("fffaf0")


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    rows[y][x0 * 3:(x1 + 1) * 3] = col * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * S), int(y1 * S)):
        span(y, x0 * S, x1 * S, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = (yy / S - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, (cx - dx) * S, (cx + dx) * S, col)


def polygon(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * S, xs[i + 1] * S, col)


def rot_ellipse(cx, cy, rx, ry, deg, col):
    a = math.radians(deg)
    pts = []
    for i in range(72):
        t = 2 * math.pi * i / 72
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * math.cos(a) - ey * math.sin(a),
                    cy + ex * math.sin(a) + ey * math.cos(a)))
    polygon(pts, col)


def disc(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def thick_line(p1, p2, width, col):
    dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    steps = max(2, int(dist / 3))
    for i in range(steps + 1):
        t = i / steps
        disc(p1[0] + (p2[0] - p1[0]) * t,
             p1[1] + (p2[1] - p1[1]) * t, width / 2, col)


def curve(p0, p1, p2, width, col):
    steps = 60
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        disc(x, y, width / 2, col)


def ring(cx, cy, rx, ry, deg, width, col):
    a = math.radians(deg)
    for i in range(160):
        t = 2 * math.pi * i / 160
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        disc(cx + ex * math.cos(a) - ey * math.sin(a),
             cy + ex * math.sin(a) + ey * math.cos(a), width / 2, col)


# tiny stroke font (grid 0..4 x 0..6), only the glyphs the note needs
FONT = {
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "U": [[(0, 0), (0, 5), (1, 6), (3, 6), (4, 5), (4, 0)]],
    "G": [[(4, 1), (3, 0), (1, 0), (0, 2), (0, 5), (1, 6), (3, 6),
           (4, 5), (4, 3), (2.4, 3)]],
    "#": [[(1.4, 0), (1.1, 6)], [(3.1, 0), (2.8, 6)],
          [(0, 2), (4, 2)], [(0, 4.2), (4, 4.2)]],
    "3": [[(0.6, 0.6), (2, 0), (3.4, 0.8), (3.2, 2.4), (1.8, 3),
           (3.2, 3.6), (3.4, 5.2), (2, 6), (0.6, 5.4)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)], [(0.8, 0), (3.2, 0)], [(0.8, 6), (3.2, 6)]],
    "S": [[(3.6, 0.8), (2, 0), (0.6, 1), (0.8, 2.6), (3.2, 3.6),
           (3.4, 5.2), (2, 6), (0.4, 5.2)]],
    "W": [[(0, 0), (0.9, 6), (2, 2.4), (3.1, 6), (4, 0)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0.6, 3.2)], [(1.4, 2.6), (4, 6)]],
    " ": [],
}


def text(s, cx, cy, size, col, width=7):
    cw = size * 0.82
    x = cx - cw * len(s) / 2
    for ch in s:
        for stroke in FONT[ch]:
            pts = [(x + gx / 4 * size * 0.62, cy - size / 2 + gy / 6 * size)
                   for gx, gy in stroke]
            for a, b in zip(pts, pts[1:]):
                thick_line(a, b, width, col)
        x += cw


def paw_print(cx, cy, scale, col, deg=0):
    a = math.radians(deg)
    def place(dx, dy, rx, ry):
        rot_ellipse(cx + dx * math.cos(a) - dy * math.sin(a),
                    cy + dx * math.sin(a) + dy * math.cos(a),
                    rx, ry, deg, col)
    place(0, 6 * scale, 13 * scale, 10 * scale)
    for dx, dy in ((-16, -6), (-6, -12), (5, -12), (15, -6)):
        place(dx * scale, dy * scale, 5.5 * scale, 7 * scale)


def scene():
    # wall with a soft vertical gradient
    for y in range(0, 690):
        t = y / 690
        col = bytes(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        rect(0, y, 1024, y + 1, col)
    # tiled backsplash
    rect(0, 520, 1024, 690, TILE)
    for x in range(0, 1025, 128):
        rect(x, 520, x + 4, 690, TILE_LINE)
    rect(0, 604, 1024, 608, TILE_LINE)
    rect(0, 520, 1024, 526, TILE_LINE)
    # table
    rect(0, 690, 1024, 1024, TABLE)
    rect(0, 690, 1024, 706, TABLE_DARK)
    for y in (790, 885, 975):
        rect(0, y, 1024, y + 5, TABLE_LINE)
    for x, y in ((140, 745), (620, 745), (330, 840), (880, 840),
                 (90, 935), (520, 935)):
        ellipse(x, y, 46, 7, TABLE_DARK)

    # sticky note keeping score (the punchline, top right)
    polygon([(712, 96), (958, 78), (970, 300), (724, 318)], NOTE_EDGE)
    polygon([(706, 88), (952, 70), (964, 292), (718, 310)], NOTE)
    polygon([(798, 56), (874, 50), (878, 92), (802, 98)], C("f7e3ac"))
    text("MUG #3", 832, 152, 52, INK, 7.5)
    text("THIS WEEK", 832, 230, 36, C("8a5a32"), 5.5)

    # shadows
    ellipse(392, 962, 262, 44, SHADOW)
    ellipse(798, 930, 190, 40, SHADOW)

    # coffee spill first, so paws and tail can sit in it
    ellipse(700, 946, 272, 60, COFFEE)
    ellipse(545, 968, 158, 42, COFFEE)
    ellipse(838, 920, 150, 46, COFFEE)
    ellipse(700, 938, 238, 48, COFFEE_DARK)
    ellipse(560, 960, 128, 32, COFFEE_DARK)
    for x, y, r in ((452, 986, 13), (486, 942, 9), (930, 972, 12),
                    (966, 926, 8), (640, 1000, 10), (408, 952, 7)):
        disc(x, y, r, COFFEE)
    curve((560, 928), (640, 912), (730, 924), 9, COFFEE_LIGHT)
    curve((760, 966), (830, 954), (900, 962), 8, COFFEE_LIGHT)
    # the evidence: paw prints walking away from the mug, toward the cat
    paw_print(812, 946, 1.45, C("c98d54"), -18)
    paw_print(698, 970, 1.45, C("c98d54"), 12)
    paw_print(588, 948, 1.45, C("c98d54"), -14)

    # tail curled around the front, tip dipped in the spill
    curve((196, 880), (210, 990), (430, 992), 56, CAT)
    curve((430, 992), (540, 990), (612, 962), 50, CAT)
    for x, y in ((268, 958), (348, 982), (452, 988), (540, 980)):
        thick_line((x, y - 24), (x + 8, y + 24), 15, CAT_DARK)
    ellipse(618, 958, 34, 24, COFFEE_DARK)

    # body, sitting bolt upright and prim
    ellipse(392, 726, 218, 252, CAT)
    ellipse(392, 770, 132, 188, CREAM)
    for x, y, dx in ((228, 640, 1), (222, 736, 1), (556, 640, -1)):
        thick_line((x, y), (x + 40 * dx, y + 14), 17, CAT_DARK)
    # grounded front leg + paw, toes neatly together
    ellipse(318, 838, 56, 138, CAT)
    ellipse(318, 952, 66, 34, CAT)
    for dx in (-24, 0, 24):
        thick_line((318 + dx, 932), (318 + dx, 958), 6, CAT_DEEP)
    # the other paw: still raised, coffee dripping off it
    curve((536, 768), (614, 748), (628, 668), 92, CAT_DARK)
    curve((536, 768), (614, 748), (628, 668), 74, CAT)
    rot_ellipse(630, 636, 62, 74, -18, CAT_DARK)
    rot_ellipse(630, 636, 55, 67, -18, CAT)
    for dx, dy in ((-30, -34), (0, -46), (30, -34)):
        disc(630 + dx, 636 + dy, 13, PINK)
    ellipse(630, 648, 27, 21, COFFEE_DARK)          # coffee-smeared pad
    ellipse(630, 700, 13, 22, COFFEE_DARK)          # drip forming
    disc(630, 756, 10, COFFEE)                      # drip falling
    disc(630, 806, 7, COFFEE)

    # ears
    polygon([(226, 348), (246, 132), (400, 258)], CAT)
    polygon([(558, 348), (538, 132), (384, 258)], CAT)
    polygon([(264, 318), (280, 188), (366, 266)], PINK)
    polygon([(520, 318), (504, 188), (418, 266)], PINK)

    # head
    ellipse(392, 408, 208, 186, CAT)
    ellipse(392, 486, 118, 84, CREAM)
    for dx in (-62, 0, 62):                          # forehead stripes
        thick_line((392 + dx, 238), (392 + dx, 292), 16, CAT_DARK)
    for side in (-1, 1):                             # cheek stripes
        thick_line((392 + 168 * side, 420), (392 + 118 * side, 436),
                    14, CAT_DARK)
        thick_line((392 + 162 * side, 472), (392 + 116 * side, 478),
                    14, CAT_DARK)
    # collar and tag
    curve((268, 548), (392, 606), (516, 548), 26, MUG)
    disc(392, 592, 27, GOLD)
    disc(392, 592, 19, GOLD_LIGHT)
    paw_print(392, 594, 0.62, CAT_DEEP)

    # eyes: huge, innocent, sliding away from the mug (to the left)
    for cx in (318, 466):
        ellipse(cx, 392, 54, 56, EYE_WHITE)
        disc(cx - 26, 374, 29, C("7a4a21"))
        disc(cx - 28, 372, 16, INK)
        disc(cx - 36, 360, 8, EYE_WHITE)
        curve((cx - 54, 358), (cx, 330), (cx + 54, 358), 10, CAT_DEEP)
    # raised brows, selling it hard
    curve((262, 306), (318, 284), (374, 304), 11, CAT_DEEP)
    curve((410, 304), (466, 284), (522, 306), 11, CAT_DEEP)
    # nose and a flat, blameless mouth
    polygon([(374, 462), (410, 462), (392, 484)], NOSE)
    thick_line((392, 484), (392, 500), 7, CAT_DEEP)
    curve((392, 500), (372, 512), (352, 504), 7, CAT_DEEP)
    curve((392, 500), (412, 512), (432, 504), 7, CAT_DEEP)
    # whiskers, stiff with virtue
    for side in (-1, 1):
        for dy, tilt in ((-16, -14), (4, 2), (24, 18)):
            thick_line((392 + 78 * side, 478 + dy),
                       (392 + 232 * side, 478 + dy + tilt), 5, CAT_DEEP)

    # tilted halo
    ring(392, 168, 152, 40, -9, 30, GOLD_LIGHT)
    ring(392, 168, 152, 40, -9, 17, GOLD)

    # the mug, freshly tipped on its side, opening toward the cat
    # handle peeking over the top
    ring(884, 764, 46, 40, 24, 28, MUG_DARK)
    ring(884, 764, 46, 40, 24, 17, MUG)
    # body: a rotated slab from opening (left) to base (right)
    polygon([(688, 742), (902, 788), (884, 918), (672, 868)], MUG)
    polygon([(688, 742), (902, 788), (898, 824), (684, 778)], MUG_DARK)
    polygon([(678, 812), (892, 858), (888, 890), (674, 842)], MUG_BAND)
    rot_ellipse(896, 852, 26, 68, 12, MUG_DARK)      # base
    rot_ellipse(680, 805, 34, 72, 12, CREAM)         # rim
    rot_ellipse(680, 805, 24, 58, 12, COFFEE_DARK)   # coffee inside
    # last of the coffee pouring out
    polygon([(656, 838), (700, 852), (716, 922), (648, 916)], COFFEE)
    ellipse(682, 924, 52, 16, COFFEE)
    # beans that escaped
    for x, y, a in ((742, 892, 30), (806, 906, -20), (688, 896, 60)):
        rot_ellipse(x, y, 15, 10, a, COFFEE_DARK)
        thick_line((x - 10, y), (x + 10, y), 4, COFFEE_LIGHT)
    # steam still rising off the crime scene
    curve((712, 706), (676, 656), (714, 612), 10, C("e8d9bd"))
    curve((714, 612), (748, 572), (716, 528), 10, C("e8d9bd"))
    curve((806, 694), (772, 646), (808, 604), 10, C("e8d9bd"))
    curve((808, 604), (840, 566), (810, 524), 10, C("e8d9bd"))


def write_png(path):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        top, bot = rows[2 * y], rows[2 * y + 1]
        for x in range(1024):
            i = x * 6
            raw += bytes((
                (top[i] + top[i + 3] + bot[i] + bot[i + 3]) >> 2,
                (top[i + 1] + top[i + 4] + bot[i + 1] + bot[i + 4]) >> 2,
                (top[i + 2] + top[i + 5] + bot[i + 2] + bot[i + 5]) >> 2,
            ))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    scene()
    try:
        os.makedirs("/output", exist_ok=True)
        target = "/output/entry.png"
    except OSError:
        target = "entry.png"
    size = write_png(target)
    print(f"wrote {target} ({size} bytes, 1024x1024)")


if __name__ == "__main__":
    main()
