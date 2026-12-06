#!/usr/bin/env python3
"""news-image-20261206: one image summing up Sunday 6 December 2026.

Draws a newspaper front page (1024x1024) with six stories from that day,
using only the Python standard library. The PNG is encoded by hand
(zlib + struct), so the program is fully deterministic: two runs write
byte-identical files.
"""

import hashlib
import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (246, 241, 229)
INK = (24, 24, 28)
NAVY = (20, 33, 61)
NAVY_LT = (38, 58, 94)
GOLD = (201, 162, 39)
RED = (178, 34, 34)
WHITE = (255, 255, 255)
GREY = (120, 120, 118)
CARD = (255, 255, 255)
SKY = (214, 232, 240)
SAND = (233, 216, 166)
MOUNT1 = (139, 94, 60)
MOUNT2 = (107, 66, 38)
DARK = (43, 43, 43)
ORANGE = (232, 106, 24)
FLAME = (245, 176, 32)
GREEN = (46, 125, 50)
GREEN_DK = (27, 77, 33)
BROWN = (101, 67, 33)
TRACK = (90, 90, 96)
CARRED = (198, 32, 40)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:(yy * self.w + x1) * 3] = bytes(c) * (x1 - x0)

    def hline(self, x, y, w, c):
        self.rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.rect(x, y, 1, h, c)

    def line(self, x0, y0, x1, y1, c, thick=1):
        dx, dy = abs(x1 - x0), abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            for a in range(thick):
                for b in range(thick):
                    self.set(x0 + a, y0 + b, c)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, c):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, c)

    def disc(self, cx, cy, r, c):
        self.circle(cx, cy, r, c)

    def ring(self, cx, cy, r, c, t=2):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if (r - t) ** 2 <= d <= r * r:
                    self.set(xx, yy, c)

    def poly(self, pts, c):
        # scanline fill of a simple polygon
        pts = [(int(px), int(py)) for px, py in pts]
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                for x in range(int(xs[i]), int(xs[i + 1]) + 1):
                    self.set(x, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            for xx in range(cx - rx, cx + rx + 1):
                if ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1:
                    self.set(xx, yy, c)


# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 bits, '#' = on.
GLYPHS = {
    'A': ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    'B': ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    'C': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'D': ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    'E': ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    'F': ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    'G': ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    'H': ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    'I': ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    'J': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'K': ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    'L': ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    'M': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    'N': ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    'O': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'P': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'Q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'R': ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    'S': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'T': ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    'U': ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    'V': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'W': ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    'X': ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    'Y': ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    'Z': ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    '0': ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    '1': ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    '2': ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    '3': ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    '4': ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    '5': ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    '6': ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    '7': ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    '8': ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    '9': ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    '.': ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ':': ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    '!': ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '?': ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    '-': ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    '(': ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ')': ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    '/': ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    '&': ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    '%': ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    '+': ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    '=': ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    '"': ("01010", "01010", "01010", "00000", "00000", "00000", "00000"),
    ' ': ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(cv, x, y, s, scale, color):
    cx = x
    for ch in s:
        g = GLYPHS.get(ch.upper(), GLYPHS[' '])
        for r in range(7):
            row = g[r]
            for c in range(5):
                if row[c] == '1':
                    cv.rect(cx + c * scale, y + r * scale, scale, scale, color)
        cx += 6 * scale
    return cx


def draw_text_centered(cv, cx, y, s, scale, color):
    draw_text(cv, cx - text_w(s, scale) // 2, y, s, scale, color)


def wrap(s, scale, maxw):
    words = s.split(' ')
    lines, cur = [], ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if text_w(t, scale) <= maxw:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def draw_para(cv, x, y, s, scale, color, maxw, lh=None):
    lh = lh or (7 * scale + 4)
    for ln in wrap(s, scale, maxw):
        draw_text(cv, x, y, ln, scale, color)
        y += lh
    return y


# ---------------------------------------------------------------- scenes
def scene_mine(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.disc(x + w - 52, y + 34, 24, (245, 200, 90))
    cv.poly([(x, y + h), (x + w * 0.30, y + h * 0.25),
             (x + w * 0.55, y + h)], MOUNT1)
    cv.poly([(x + w * 0.45, y + h), (x + w * 0.72, y + h * 0.18),
             (x + w, y + h)], MOUNT2)
    # mine headframe tower
    bx, by = x + 58, y + h - 108
    cv.line(bx, by + 108, bx + 26, by, DARK, 5)
    cv.line(bx + 66, by + 108, bx + 40, by, DARK, 5)
    cv.line(bx, by + 108, bx + 66, by + 108, DARK, 5)
    cv.line(bx + 8, by + 74, bx + 58, by + 74, DARK, 4)
    cv.line(bx + 14, by + 40, bx + 52, by + 40, DARK, 4)
    cv.line(bx + 26, by, bx + 66, by + 108, DARK, 3)
    cv.line(bx + 40, by, bx, by + 108, DARK, 3)
    cv.ring(bx + 33, by - 2, 11, DARK, 4)
    # conveyor + huts
    cv.line(bx + 66, by + 100, x + w - 30, y + h - 20, DARK, 4)
    cv.rect(x + w - 128, y + h - 52, 96, 52, (122, 88, 60))
    cv.poly([(x + w - 136, y + h - 52), (x + w - 80, y + h - 78),
             (x + w - 24, y + h - 52)], (74, 52, 32))
    cv.rect(x + w - 108, y + h - 34, 18, 34, DARK)
    # ground
    cv.rect(x, y + h - 14, w, 14, (160, 124, 74))


def scene_tunnel(cv, x, y, w, h):
    cv.rect(x, y, w, h, (168, 168, 164))
    # mountain with an arched tunnel mouth, all inside the box
    cx, cy, rx, ry = x + w // 2, y + h - 18, w // 2 - 14, h - 30
    pts = [(x + 14, y + h - 18)]
    for i in range(19):
        a = math.pi * (18 - i) / 18.0
        pts.append((cx + rx * math.cos(a), cy - ry * math.sin(a)))
    pts.append((x + w - 14, y + h - 18))
    cv.poly(pts, (18, 18, 20))
    # flames inside the mouth
    base = y + h - 18
    cv.poly([(cx - 52, base), (cx - 34, base - 52), (cx - 14, base - 20),
             (cx + 2, base - 64), (cx + 20, base - 24), (cx + 40, base - 46),
             (cx + 56, base)], ORANGE)
    cv.poly([(cx - 30, base), (cx - 16, base - 34), (cx + 4, base - 12),
             (cx + 14, base - 40), (cx + 32, base)], FLAME)
    cv.poly([(cx - 12, base), (cx - 2, base - 22), (cx + 14, base)],
            (255, 236, 160))
    # smoke
    cv.disc(cx - 44, y + 20, 11, (96, 96, 96))
    cv.disc(cx + 6, y + 12, 14, (110, 110, 110))
    cv.disc(cx + 52, y + 22, 10, (96, 96, 96))
    # road
    cv.rect(x, y + h - 18, w, 18, (52, 52, 56))
    for i in range(6):
        cv.rect(x + 14 + i * 52, y + h - 10, 26, 4, (240, 200, 60))


def scene_flag(cv, x, y, w, h):
    stripe = h // 13
    for i in range(13):
        c = RED if i % 2 == 0 else WHITE
        cv.rect(x, y + i * stripe, w, stripe + 1, c)
    cw, ch = int(w * 0.4), stripe * 7
    cv.rect(x, y, cw, ch, NAVY)
    for r in range(5):
        for c_ in range(6):
            px = x + 12 + c_ * (cw - 20) // 5
            py = y + 8 + r * (ch - 14) // 4
            cv.disc(px, py, 3, WHITE)
    # mourning band across the lower corner
    cv.poly([(x + w - 118, y + h), (x + w, y + h - 118),
             (x + w, y + h - 84), (x + w - 84, y + h)], (20, 20, 20))


def scene_protest(cv, x, y, w, h):
    cv.rect(x, y, w, h, (232, 214, 178))
    # skyline along the bottom of the box
    base = y + h - 34
    heights = [26, 38, 22, 42, 30, 36, 24, 40]
    bw = (w - 16) // 8
    for i, hh in enumerate(heights):
        cv.rect(x + 8 + i * bw, base - hh, bw - 4, hh + 34, (88, 84, 78))
    cv.rect(x, base, w, 34, (64, 60, 54))
    # crowd: heads and shoulders in the bottom strip
    for i in range(9):
        px = x + 22 + i * (w - 44) // 8
        cv.disc(px, y + h - 22, 8, DARK)
        cv.poly([(px - 10, y + h), (px - 7, y + h - 16),
                 (px + 7, y + h - 16), (px + 10, y + h)], DARK)
    # placards
    for px in [x + 52, x + w // 2 - 6, x + w - 62]:
        cv.vline(px, y + h - 62, 22, DARK)
        cv.rect(px - 17, y + h - 78, 34, 16, WHITE)
        cv.hline(px - 12, y + h - 73, 24, RED)
        cv.hline(px - 12, y + h - 67, 24, INK)
    # small flag
    fx, fy = x + w // 2 + 52, y + h - 84
    cv.vline(fx, fy, 40, DARK)
    cv.rect(fx, fy, 44, 7, RED)
    cv.rect(fx, fy + 7, 44, 14, WHITE)
    cv.rect(fx, fy + 21, 44, 7, RED)
    cv.poly([(fx + 22, fy + 9), (fx + 16, fy + 19), (fx + 28, fy + 19)],
            GREEN_DK)


def scene_f1(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.disc(x + w - 44, y + 26, 18, (245, 200, 90))
    cv.rect(x, y + h - 28, w, 28, TRACK)
    cv.rect(x, y + h - 30, w, 3, WHITE)
    for i in range(5):
        cv.rect(x + 12 + i * 56, y + h - 16, 28, 4, WHITE)
    # speed lines
    for i, yy in enumerate([y + 22, y + 36, y + 50]):
        cv.rect(x + 10, yy, 70 - i * 12, 4, WHITE)
    # race car
    cx, cy = x + w // 2 - 10, y + h - 52
    cv.poly([(cx - 92, cy + 18), (cx - 92, cy + 2), (cx - 58, cy - 6),
             (cx - 20, cy - 10), (cx + 8, cy - 22), (cx + 52, cy - 20),
             (cx + 78, cy - 6), (cx + 92, cy + 4), (cx + 92, cy + 18)],
            CARRED)
    cv.poly([(cx - 8, cy - 20), (cx + 14, cy - 34), (cx + 40, cy - 32),
             (cx + 46, cy - 20)], (30, 30, 34))
    cv.poly([(cx + 74, cy - 30), (cx + 74, cy - 6), (cx + 92, cy - 6),
             (cx + 92, cy - 30)], DARK)
    cv.rect(cx + 70, cy - 34, 26, 5, DARK)
    cv.disc(cx - 58, cy + 18, 16, (18, 18, 18))
    cv.disc(cx + 58, cy + 18, 16, (18, 18, 18))
    cv.disc(cx - 58, cy + 18, 7, (180, 180, 180))
    cv.disc(cx + 58, cy + 18, 7, (180, 180, 180))
    draw_text(cv, cx - 30, cy - 8, "44", 2, WHITE)
    # chequered flag
    fx = x + w - 34
    cv.vline(fx, y + 12, 56, DARK)
    for r in range(3):
        for c_ in range(4):
            if (r + c_) % 2 == 0:
                cv.rect(fx + 2 + c_ * 9, y + 12 + r * 9, 9, 9, DARK)


def scene_forest(cv, x, y, w, h):
    cv.rect(x, y, w, h, SKY)
    cv.disc(x + 36, y + 22, 14, (245, 200, 90))
    # hill as a polygon inside the box
    cv.poly([(x, y + h), (x + w * 0.25, y + h - 34),
             (x + w * 0.6, y + h - 46), (x + w * 0.85, y + h - 26),
             (x + w, y + h - 34), (x + w, y + h)], (120, 168, 96))
    # pines
    for tx, th in [(x + 30, 52), (x + w - 30, 56)]:
        cv.rect(tx - 3, y + h - 18, 6, 18, BROWN)
        cv.poly([(tx - 18, y + h - 16), (tx, y + h - th),
                 (tx + 18, y + h - 16)], GREEN_DK)
        cv.poly([(tx - 14, y + h - 30), (tx, y + h - th - 8),
                 (tx + 14, y + h - 30)], GREEN)
    # signpost
    sx = x + w // 2 - 3
    cv.rect(sx, y + h - 52, 6, 52, BROWN)
    cv.rect(x + w // 2 - 78, y + h - 58, 156, 24, (20, 20, 20))
    cv.rect(x + w // 2 - 75, y + h - 55, 150, 18, (222, 184, 135))
    draw_text_centered(cv, x + w // 2, y + h - 52, "JOHN WAYNE", 2,
                       (74, 44, 20))


# ---------------------------------------------------------------- page
def card(cv, x, y, w, h):
    cv.rect(x, y, w, h, CARD)
    cv.rect(x, y, w, 2, INK)
    cv.rect(x, y, 2, h, INK)
    cv.rect(x + w - 2, y, 2, h, INK)
    cv.rect(x, y + h - 2, w, 2, INK)


def story_panel(cv, x, y, w, h, kicker, headline, summary, scene, frac=0.52):
    card(cv, x, y, w, h)
    ih = int(h * frac)
    scene(cv, x + 6, y + 6, w - 12, ih - 6)
    tx = x + 14
    tw = w - 28
    ty = y + ih + 12
    draw_text(cv, tx, ty, kicker, 2, RED)
    ty += 24
    ty = draw_para(cv, tx, ty, headline, 3, INK, tw, lh=25)
    draw_para(cv, tx, ty + 4, summary, 2, (64, 64, 64), tw, lh=17)


def build():
    cv = Canvas(W, H, PAPER)

    # masthead
    cv.rect(24, 24, 976, 140, NAVY)
    cv.rect(24, 24, 976, 4, GOLD)
    cv.rect(24, 160, 976, 4, GOLD)
    draw_text_centered(cv, 512, 40, "THE DAY'S NEWS IN ONE IMAGE", 2, GOLD)
    draw_text_centered(cv, 512, 66, "THE WORLD IN ONE DAY", 7, WHITE)
    draw_text_centered(cv, 512, 126, "SUNDAY, 6 DECEMBER 2026", 4, (255, 214, 90))

    # lead story: Pakistan mine siege
    lx, ly, lw, lh = 24, 180, 976, 268
    card(cv, lx, ly, lw, lh)
    scene_mine(cv, lx + 6, ly + 6, 430, lh - 12)
    tx = lx + 452
    draw_text(cv, tx, ly + 26, "PAKISTAN", 2, RED)
    draw_text(cv, tx, ly + 52, "MINE SIEGE ENDS:", 4, INK)
    draw_text(cv, tx, ly + 86, "8 HOSTAGES DEAD", 4, INK)
    draw_para(cv, tx, ly + 128,
              "GUNMEN STORMED THE REKO DIQ COPPER-GOLD MINE IN "
              "BALOCHISTAN AND HELD DOZENS HOSTAGE. AFTER A DAY-LONG "
              "STANDOFF, TROOPS KILLED ALL 7 ATTACKERS. 8 HOSTAGES "
              "DIED, INCLUDING 1 AUSTRALIAN AND 2 SOUTH AFRICANS.",
              2, (64, 64, 64), lw - 468, lh=18)

    # second row: China tunnel fire | Fort Hood execution
    story_panel(cv, 24, 464, 480, 240, "CHINA",
                "TUNNEL FIRE KILLS 26",
                "A TRUCK CAUGHT FIRE IN AN EXPRESSWAY TUNNEL. "
                "26 PEOPLE DIED, STATE MEDIA SAID.",
                scene_tunnel, frac=0.46)
    story_panel(cv, 520, 464, 480, 240, "UNITED STATES",
                "FORT HOOD GUNMAN EXECUTED",
                "THE US ARMY EXECUTED NIDAL HASAN BY FIRING SQUAD, "
                "17 YEARS AFTER HE KILLED 13 PEOPLE AT FORT HOOD.",
                scene_flag, frac=0.46)

    # third row: Lebanon | F1 | forest
    story_panel(cv, 24, 720, 314, 252, "LEBANON",
                "HEZBOLLAH VOWS MORE PROTESTS",
                "HEZBOLLAH VOWS BEIRUT PROTESTS GO ON INTO A FIFTH DAY.",
                scene_protest, frac=0.42)
    story_panel(cv, 355, 720, 314, 252, "SPORT",
                "HADJAR TAKES MAIDEN F1 POLE",
                "ISACK HADJAR TOOK HIS FIRST F1 POLE, FOR THE ABU "
                "DHABI GRAND PRIX.",
                scene_f1, frac=0.42)
    story_panel(cv, 686, 720, 314, 252, "UNITED STATES",
                "FOREST RENAMED FOR JOHN WAYNE",
                "A NATIONAL FOREST IN CALIFORNIA NOW BEARS THE "
                "ACTOR'S NAME.",
                scene_forest, frac=0.42)

    # footer
    draw_text_centered(cv, 512, 986,
                       "SIX STORIES FROM SUNDAY 6 DECEMBER 2026", 2,
                       (90, 90, 90))
    return cv


# ---------------------------------------------------------------- PNG
def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def encode_png(cv):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    data = encode_png(build())
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes) sha256=%s"
          % (path, len(data), hashlib.sha256(data).hexdigest()))


if __name__ == "__main__":
    main()
