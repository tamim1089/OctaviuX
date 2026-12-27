"""The tiny window at the bottom right: what the camera sees, your hand, and the current action.

It is a plain X11 override-redirect window, so GNOME keeps it on top without a title bar,
and its input region is empty, so clicks go through it.
"""
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from Xlib import X, display
from Xlib.ext import shape

BONES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
         (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]
INK, PAPER, ACCENT = (24, 26, 28), (238, 243, 246), (60, 120, 235)     # BGR


def font(size):
    try:
        f = subprocess.run(["fc-match", "-f", "%{file}", "sans:medium"], capture_output=True, text=True, timeout=2).stdout
        return ImageFont.truetype(f, size)
    except (OSError, subprocess.SubprocessError):
        return ImageFont.load_default(size)


class Overlay:
    W, H, BAR = 368, 207, 32

    def __init__(self, margin=16, picture=True):
        if not picture:
            self.H, self.BAR = 0, 32
        self.d = display.Display()
        s = self.d.screen()
        self.size = (s.width_in_pixels, s.height_in_pixels)
        self.win = s.root.create_window(
            self.size[0] - self.W - margin, self.size[1] - self.H - self.BAR - margin, self.W, self.H + self.BAR, 0,
            s.root_depth, X.InputOutput, X.CopyFromParent, override_redirect=True, background_pixel=s.black_pixel)
        self.win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
        self.win.set_wm_name("OctaviuX")
        self.win.map()
        self.gc = self.win.create_gc()
        self.depth = s.root_depth
        self.margin, self.font, self.big = margin, font(17), font(19)
        self.box, self.lines = None, None
        self.wheel, self.view = None, None

    def _window(self, x, y, w, h):
        s = self.d.screen()
        win = s.root.create_window(x, y, w, h, 0, s.root_depth, X.InputOutput, X.CopyFromParent,
                                   override_redirect=True, background_pixel=s.black_pixel)
        win.shape_rectangles(shape.SO.Set, shape.SK.Input, X.Unsorted, 0, 0, [])
        return win

    def _put(self, win, img, x=0, y=0):
        """img: PIL picture, sent in strips because X limits the size of one message."""
        a = np.asarray(img.convert("RGB"))[..., ::-1]
        a = np.dstack([a, np.full(a.shape[:2], 255, np.uint8)])
        for r in range(0, a.shape[0], 120):
            b = a[r:r + 120]
            win.put_image(self.gc, x, y + r, a.shape[1], b.shape[0], X.ZPixmap, self.depth, 0, b.tobytes())

    def card(self, lines):
        """A question or list above the tiny window. Empty lines close it."""
        if lines == self.lines:
            return
        self.lines = list(lines)
        if self.box:
            self.box.destroy()
            self.box = None
        if lines:
            w = max(self.W, int(max(self.big.getlength(t) for t in lines)) + 36)
            h = 34 * len(lines) + 20
            im = Image.new("RGB", (w, h), PAPER[::-1])
            d = ImageDraw.Draw(im)
            for i, t in enumerate(lines):
                d.text((18, 27 + 34 * i), t, font=self.big, fill=INK[::-1], anchor="lm")
            d.rectangle((0, 0, 5, h), fill=ACCENT[::-1])
            self.box = self._window(self.size[0] - w - self.margin,
                                    self.size[1] - self.H - self.BAR - 2 * self.margin - h + 8, w, h)
            self.box.map()
            self._put(self.box, im)
        self.d.flush()

    def ring(self, view):
        """Eight labels around the cursor while a pinch is held. view: (cursor, {way: name}, chosen way) or None."""
        if view == self.view:
            return
        self.view = view
        if self.wheel:
            self.wheel.destroy()
            self.wheel = None
        if view:
            (cx, cy), names, hot = view
            W, H, h = 560, 300, 40
            x = int(min(max(cx - W / 2, 0), self.size[0] - W))
            y = int(min(max(cy - H / 2, 0), self.size[1] - H))
            im, chips = Image.new("RGB", (W, H), PAPER[::-1]), [(W // 2 - 7, H // 2 - 7, 14, 14)]
            d = ImageDraw.Draw(im)
            d.rectangle((W // 2 - 7, H // 2 - 7, W // 2 + 7, H // 2 + 7), fill=(PAPER if hot else ACCENT)[::-1])
            for way, name in names.items():
                w = int(self.font.getlength(name)) + 24
                sx, sy = ("right" in way) - ("left" in way), ("down" in way) - ("up" in way)
                px = W // 2 + sx * (76 if sx and not sy else 60) - (w if sx < 0 else 0 if sx > 0 else w // 2)
                py = H // 2 + sy * (62 if sx else 118) - h // 2
                d.rectangle((px, py, px + w, py + h), fill=(ACCENT if way == hot else PAPER)[::-1])
                d.text((px + w // 2, py + h // 2), name, font=self.font, fill=(PAPER if way == hot else INK)[::-1], anchor="mm")
                chips.append((px, py, w, h))
            self.wheel = self._window(x, y, W, H)
            self.wheel.shape_rectangles(shape.SO.Set, shape.SK.Bounding, X.Unsorted, 0, 0, chips)
            self.wheel.map()
            self._put(self.wheel, im)
        self.d.flush()

    def strip(self, label, level, busy):
        """Voice only: a sound level where the camera picture would be."""
        im = Image.new("RGB", (self.W, self.BAR), PAPER[::-1])
        d = ImageDraw.Draw(im)
        d.text((10, self.BAR // 2), label, font=self.font, fill=INK[::-1], anchor="lm")
        n = int(min(1.0, max(0.0, (20 * np.log10(level + 1e-6) + 62) / 40)) * 40)
        d.rectangle((self.W - 50, self.BAR // 2 - 3, self.W - 50 + n, self.BAR // 2 + 3), fill=(ACCENT if busy else INK)[::-1])
        self._put(self.win, im)
        self.d.flush()

    def draw(self, img, scale, hands, label, busy):
        """img: BGR camera picture. scale: full-size pixels per img pixel."""
        small = cv2.flip(cv2.resize(img, (self.W, self.H), interpolation=cv2.INTER_AREA), 1)
        m = max(small[::4, ::4].mean(), 2) / 255
        g = min(4.0, max(1.0, np.log(m) / np.log(0.43)))
        small = cv2.LUT(small, (255 * (np.arange(256) / 255) ** (1 / g)).astype(np.uint8))
        for hand in hands:
            k = self.W / (img.shape[1] * scale)
            p = hand.pts * k
            p[:, 0] = self.W - p[:, 0]
            p = np.round(p * 8).astype(int)
            col = ACCENT if busy else PAPER
            for a, b in BONES:
                cv2.line(small, tuple(p[a]), tuple(p[b]), INK, 4, cv2.LINE_AA, 3)
            for a, b in BONES:
                cv2.line(small, tuple(p[a]), tuple(p[b]), col, 2, cv2.LINE_AA, 3)
        out = np.empty((self.H + self.BAR, self.W, 3), np.uint8)
        out[:self.H] = small
        bar = Image.new("RGB", (self.W, self.BAR), PAPER[::-1])
        ImageDraw.Draw(bar).text((10, self.BAR // 2), label, font=self.font, fill=INK[::-1], anchor="lm")
        out[self.H:] = np.asarray(bar)[..., ::-1]
        out = cv2.cvtColor(out, cv2.COLOR_BGR2BGRA)
        for y in range(0, len(out), 120):                    # X limits the size of one message
            self.win.put_image(self.gc, 0, y, self.W, len(out[y:y + 120]), X.ZPixmap, self.depth, 0, out[y:y + 120].tobytes())
        self.d.flush()

    def close(self):
        self.win.destroy()
        self.d.close()


class Grid:
    """Nine numbered areas over the screen. Say a number to zoom into it, then "click"."""
    def __init__(self):
        self.ov, self.on, self.r = None, False, None

    def show(self):
        if self.ov is None:
            self.ov = Overlay.__new__(Overlay)              # its own X connection: the voice thread draws this
            self.ov.d = display.Display()
            s = self.ov.d.screen()
            self.ov.size, self.ov.depth = (s.width_in_pixels, s.height_in_pixels), s.root_depth
            self.ov.gc, self.ov.big = s.root.create_gc(), font(22)
        self.on, self.r = True, (0, 0, *self.ov.size)
        return self._draw()

    def pick(self, n):
        x, y, w, h = self.r
        i, j = (n - 1) % 3, (n - 1) // 3
        self.r = (x + i * w / 3, y + j * h / 3, w / 3, h / 3)
        return self._draw()

    def _draw(self):
        self._clear()
        x, y, w, h = self.r
        small = w < 150                                     # too small for numbers: just a frame to click in
        ov = self.ov
        self.win = ov._window(int(x), int(y), max(int(w), 12), max(int(h), 12))
        W, H = max(int(w), 12), max(int(h), 12)
        lines = [(0, 0, W, 2), (0, H - 2, W, 2), (0, 0, 2, H), (W - 2, 0, 2, H)]
        tags = []
        if not small:
            lines += [(0, k * H // 3 - 1, W, 2) for k in (1, 2)] + [(k * W // 3 - 1, 0, 2, H) for k in (1, 2)]
            tags = [(int((k % 3 + 0.5) * W / 3) - 16, int((k // 3 + 0.5) * H / 3) - 16) for k in range(9)]
        self.win.shape_rectangles(shape.SO.Set, shape.SK.Bounding, X.Unsorted, 0, 0, lines + [(a, b, 32, 32) for a, b in tags])
        self.win.change_attributes(background_pixel=(ACCENT[2] << 16) | (ACCENT[1] << 8) | ACCENT[0])
        self.win.map()
        for k, (a, b) in enumerate(tags):
            im = Image.new("RGB", (32, 32), PAPER[::-1])
            ImageDraw.Draw(im).text((16, 16), str(k + 1), font=ov.big, fill=INK[::-1], anchor="mm")
            ov._put(self.win, im, a, b)
        ov.d.flush()
        return x + w / 2, y + h / 2

    def _clear(self):
        if getattr(self, "win", None):
            self.win.destroy()
            self.ov.d.flush()
            self.win = None

    def hide(self):
        self._clear()
        self.on = False
