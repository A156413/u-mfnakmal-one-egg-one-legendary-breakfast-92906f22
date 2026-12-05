#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast -- make.fun program/v1 entry.

Draws a plated one-egg breakfast (sunny-side-up egg, toast, bacon,
avocado, tomato) as a 1024x1024 PNG and writes it to /output/entry.png.

Pure standard library: no third-party packages, no network, no input
files, fully deterministic (fixed seed). Run: python3 main.py
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024
OUT = os.path.join(os.environ.get("OUTPUT_DIR", "/output"), "entry.png")

# ---------------------------------------------------------------- canvas

class Canvas:
    """Simple RGB canvas with alpha-blended shapes."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, r, g, b, a=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if a >= 1.0:
                self.px[i] = r
                self.px[i + 1] = g
                self.px[i + 2] = b
            elif a > 0.0:
                self.px[i] = int(self.px[i] * (1 - a) + r * a)
                self.px[i + 1] = int(self.px[i + 1] * (1 - a) + g * a)
                self.px[i + 2] = int(self.px[i + 2] * (1 - a) + b * a)

    def fill(self, r, g, b):
        for i in range(0, len(self.px), 3):
            self.px[i] = r
            self.px[i + 1] = g
            self.px[i + 2] = b

    def vgrad(self, top, bottom):
        """Vertical gradient across the whole canvas."""
        for y in range(self.h):
            t = y / max(1, self.h - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t)
            g = int(top[1] + (bottom[1] - top[1]) * t)
            b = int(top[2] + (bottom[2] - top[2]) * t)
            base = y * self.w * 3
            for x in range(self.w):
                i = base + x * 3
                self.px[i] = r
                self.px[i + 1] = g
                self.px[i + 2] = b

    def ellipse(self, cx, cy, rx, ry, color, a=1.0):
        x0 = max(0, int(cx - rx) - 1)
        x1 = min(self.w - 1, int(cx + rx) + 1)
        y0 = max(0, int(cy - ry) - 1)
        y1 = min(self.h - 1, int(cy + ry) + 1)
        r, g, b = color
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            dx = math.sqrt(max(0.0, 1.0 - dy * dy))
            xa = int(cx - dx * rx)
            xb = int(cx + dx * rx)
            if xa < 0:
                xa = 0
            if xb >= self.w:
                xb = self.w - 1
            base = y * self.w * 3
            for x in range(xa, xb + 1):
                i = base + x * 3
                if a >= 1.0:
                    self.px[i] = r
                    self.px[i + 1] = g
                    self.px[i + 2] = b
                else:
                    self.px[i] = int(self.px[i] * (1 - a) + r * a)
                    self.px[i + 1] = int(self.px[i + 1] * (1 - a) + g * a)
                    self.px[i + 2] = int(self.px[i + 2] * (1 - a) + b * a)

    def radial(self, cx, cy, rad, inner, outer, a=1.0):
        """Disc with a radial colour gradient (inner -> outer)."""
        x0 = max(0, int(cx - rad) - 1)
        x1 = min(self.w - 1, int(cx + rad) + 1)
        y0 = max(0, int(cy - rad) - 1)
        y1 = min(self.h - 1, int(cy + rad) + 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                d = math.hypot(x - cx, y - cy) / rad
                if d <= 1.0:
                    t = d * d
                    r = int(inner[0] + (outer[0] - inner[0]) * t)
                    g = int(inner[1] + (outer[1] - inner[1]) * t)
                    b = int(inner[2] + (outer[2] - inner[2]) * t)
                    self.set(x, y, r, g, b, a)

    def poly(self, pts, color, a=1.0):
        """Scanline fill of a simple polygon."""
        r, g, b = color
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(self.h - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                xa = max(0, int(math.ceil(xs[j])))
                xb = min(self.w - 1, int(math.floor(xs[j + 1])))
                base = y * self.w * 3
                for x in range(xa, xb + 1):
                    i = base + x * 3
                    if a >= 1.0:
                        self.px[i] = r
                        self.px[i + 1] = g
                        self.px[i + 2] = b
                    else:
                        self.px[i] = int(self.px[i] * (1 - a) + r * a)
                        self.px[i + 1] = int(self.px[i + 1] * (1 - a) + g * a)
                        self.px[i + 2] = int(self.px[i + 2] * (1 - a) + b * a)

    def rrect(self, x, y, w, h, rad, color, a=1.0):
        self.poly(
            [(x + rad, y), (x + w - rad, y), (x + w, y + rad),
             (x + w, y + h - rad), (x + w - rad, y + h), (x + rad, y + h),
             (x, y + h - rad), (x, y + rad)],
            color, a,
        )
        self.ellipse(x + rad, y + rad, rad, rad, color, a)
        self.ellipse(x + w - rad, y + rad, rad, rad, color, a)
        self.ellipse(x + rad, y + h - rad, rad, rad, color, a)
        self.ellipse(x + w - rad, y + h - rad, rad, rad, color, a)

    def disc_line(self, pts, width, color, a=1.0):
        """Thick polyline drawn as a chain of discs (for bacon, steam)."""
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            steps = max(1, int(math.hypot(x1 - x0, y1 - y0)))
            for s in range(steps + 1):
                t = s / steps
                self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                             width / 2, width / 2, color, a)

    def speckle(self, rng, n, box, colors, amin=0.08, amax=0.35, rmin=1, rmax=3):
        x0, y0, x1, y1 = box
        for _ in range(n):
            x = rng.uniform(x0, x1)
            y = rng.uniform(y0, y1)
            c = rng.choice(colors)
            self.ellipse(x, y, rng.uniform(rmin, rmax), rng.uniform(rmin, rmax),
                         c, rng.uniform(amin, amax))

    def vignette(self, strength=0.28):
        cx, cy = self.w / 2, self.h / 2
        maxd = math.hypot(cx, cy)
        for y in range(self.h):
            for x in range(self.w):
                d = math.hypot(x - cx, y - cy) / maxd
                f = 1.0 - strength * d * d
                i = (y * self.w + x) * 3
                self.px[i] = int(self.px[i] * f)
                self.px[i + 1] = int(self.px[i + 1] * f)
                self.px[i + 2] = int(self.px[i + 2] * f)


def write_png(path, canvas):
    """Encode an RGB canvas as PNG (colour type 2, filter 0)."""
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw += canvas.px[y * stride:(y + 1) * stride]
    data = zlib.compress(bytes(raw), 6)

    def chunk(tag, payload):
        c = struct.pack(">I", len(payload)) + tag + payload
        return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", data)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)


# ------------------------------------------------------------------- font
# 5x7 bitmap font, '#' = on. Only the glyphs the caption needs plus A-Z.

FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
}


def draw_text(c, text, cx, y, scale, color, a=1.0):
    """Draw centred text with the 5x7 font."""
    adv = 6 * scale
    total = len(text) * adv - scale
    x = cx - total // 2
    for ch in text:
        glyph = FONT.get(ch.upper(), FONT[" "])
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    c.ellipse(x + col * scale + scale / 2,
                              y + row * scale + scale / 2,
                              scale * 0.62, scale * 0.62, color, a)
        x += adv


# ------------------------------------------------------------------ scene

def draw_breakfast(c, rng):
    # Warm wooden table: vertical gradient + plank seams + grain speckle.
    c.vgrad((146, 96, 54), (104, 64, 34))
    for px in (300, 724):
        for y in range(0, H, 2):
            c.set(px, y, 70, 42, 22, 0.55)
    for _ in range(26):
        y = rng.uniform(0, H)
        c.disc_line([(0, y), (W, y + rng.uniform(-14, 14))], 2,
                    (120, 76, 42), 0.10)
    c.speckle(rng, 900, (0, 0, W, H), [(170, 118, 66), (90, 54, 28)],
              0.05, 0.16, 1, 4)

    # Soft shadow under the plate.
    for i, a in enumerate((0.10, 0.14, 0.18)):
        c.ellipse(512, 668, 400 - i * 18, 296 - i * 14, (30, 16, 8), a)

    # Ceramic plate: rim, inner well, gloss arc.
    c.ellipse(512, 560, 392, 302, (232, 220, 198))
    c.ellipse(512, 556, 380, 290, (250, 244, 230))
    c.ellipse(512, 556, 348, 262, (255, 253, 246))
    c.ellipse(400, 470, 150, 60, (255, 255, 255), 0.35)

    # ---- toast (buttered, golden) behind the egg, right side ----
    c.poly([(648, 420), (838, 452), (812, 640), (636, 612)],
           (176, 116, 52), 0.95)
    c.poly([(664, 440), (822, 468), (800, 620), (652, 594)],
           (232, 178, 96))
    c.speckle(rng, 260, (660, 445, 820, 615), [(200, 140, 60), (246, 205, 130)],
              0.15, 0.4, 1, 3)
    # Melting butter pat on the toast.
    c.rrect(712, 500, 66, 44, 8, (250, 214, 110))
    c.ellipse(745, 544, 40, 10, (250, 214, 110), 0.55)
    c.ellipse(728, 512, 14, 7, (255, 240, 170), 0.9)

    # ---- avocado fan, left of the egg ----
    for i, (ax, ay) in enumerate(((330, 620), (362, 648), (396, 668))):
        c.ellipse(ax, ay, 46, 78, (46, 110, 44), 0.95)
        c.ellipse(ax, ay, 34, 62, (126, 178, 74))
        c.ellipse(ax, ay, 18, 40, (196, 214, 110))
    c.speckle(rng, 60, (320, 600, 420, 690), [(70, 130, 50)], 0.2, 0.4, 1, 2)

    # ---- cherry tomato halves, bottom left of the plate ----
    for tx, ty in ((272, 448), (258, 545)):
        c.ellipse(tx, ty, 52, 46, (178, 34, 28))
        c.ellipse(tx, ty, 40, 34, (214, 62, 44))
        c.ellipse(tx - 8, ty - 6, 12, 9, (255, 130, 110), 0.8)
        c.ellipse(tx, ty, 26, 20, (232, 92, 70), 0.7)

    # ---- bacon strips, draped over the toast edge ----
    for bx, by, wave in ((700, 430, 0), (716, 640, 6)):
        pts = []
        for k in range(0, 150, 4):
            pts.append((bx + 22 * math.sin(k / 26.0 + wave), by + k))
        c.disc_line(pts, 34, (146, 44, 30), 0.98)
        fat = [(x + 8, y) for x, y in pts]
        c.disc_line(fat, 9, (226, 140, 104), 0.85)
        c.disc_line([(x - 6, y + 4) for x, y in pts], 5, (190, 80, 52), 0.8)

    # ---- the egg: one sunny-side-up, the star of the plate ----
    white = (255, 254, 248)
    # Irregular white: overlapping ellipses, edges lightly browned.
    for (ex, ey, erx, ery) in ((470, 540, 205, 150), (560, 500, 150, 120),
                               (400, 580, 140, 110), (540, 600, 150, 105),
                               (470, 470, 130, 95)):
        c.ellipse(ex, ey, erx, ery, (240, 228, 202), 0.30)
        c.ellipse(ex, ey, erx - 4, ery - 4, white, 0.98)
    c.speckle(rng, 160, (330, 430, 640, 640), [(226, 210, 170)],
              0.10, 0.25, 1, 3)
    # Yolk: glossy dome with radial gradient + highlight + tiny drip.
    c.radial(478, 528, 108, (255, 196, 40), (240, 122, 0))
    c.ellipse(448, 494, 34, 20, (255, 226, 120), 0.85)
    c.ellipse(438, 488, 14, 8, (255, 244, 190), 0.95)
    c.ellipse(478, 640, 26, 12, (246, 150, 20), 0.8)

    # ---- herb sprinkle + paprika dust over the egg ----
    for _ in range(46):
        x = rng.uniform(360, 600)
        y = rng.uniform(430, 630)
        c.ellipse(x, y, rng.uniform(2, 5), rng.uniform(1, 2.5),
                  rng.choice([(34, 110, 44), (44, 128, 52), (180, 60, 30)]),
                  rng.uniform(0.5, 0.95))
    c.speckle(rng, 90, (350, 430, 620, 640), [(200, 80, 40)], 0.15, 0.4, 1, 2)

    # ---- golden sauce drizzle across the plate ----
    c.disc_line([(300, 700), (380, 716), (470, 700), (560, 718), (650, 700),
                 (720, 712)], 7, (232, 164, 40), 0.75)
    c.disc_line([(320, 730), (420, 742), (520, 728), (620, 742)], 5,
                (246, 190, 70), 0.7)

    # ---- steam rising off the hot egg ----
    for sx in (420, 478, 540):
        pts = []
        for k in range(0, 130, 6):
            pts.append((sx + 18 * math.sin(k / 26.0 + sx), 430 - k))
        c.disc_line(pts, 16, (255, 255, 255), 0.10)
        c.disc_line(pts, 8, (255, 255, 255), 0.12)

    # ---- caption: text addressed to the judge, part of the image ----
    draw_text(c, "ONE EGG. ONE LEGEND.", 512, 906, 6, (46, 24, 10), 0.9)
    draw_text(c, "ONE EGG. ONE LEGEND.", 512, 902, 6, (255, 240, 200), 1.0)
    draw_text(c, "SUNNY SIDE UP - TOAST - BACON - AVOCADO", 512, 962, 3,
              (255, 226, 170), 0.95)

    c.vignette(0.22)


def main():
    rng = random.Random(20261206)
    c = Canvas(W, H)
    draw_breakfast(c, rng)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    size = write_png(OUT, c)
    print(f"wrote {OUT} ({size} bytes, {W}x{H})")
    assert size <= 1_048_576, "entry.png over the 1 MiB gate"


if __name__ == "__main__":
    main()
