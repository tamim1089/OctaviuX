"""One pinch for everything, in place of finger counting. Start with ./run.sh --ring

Pinch thumb and finger once and he takes your hand. Then: a quick pinch clicks. Pinch, pull
up or down and let go moves one page. Keep holding and it scrolls, further is faster. Pinch and pull
another way and let go: that is a command. Hold the pinch still and a ring shows which way is which.
Bring the hand back to the middle to cancel. Two hands pinched and pulled apart zoom.

The ring is a marking menu (Kurtenbach and Buxton, "The Limits of Expert Performance Using Hierarchic
Marking Menus", CHI 1993): the pull is the same with and without the labels, so slow use teaches fast
use. With 8 ways and 2 levels their users made fewer than 10% errors with pen and mouse. The pinch
as the only sign follows Wilson, "Robust Computer Vision-Based Detection of Pinching", UIST 2006.
"""
import math

from . import device as D
from .gestures import Gestures, Shape

_e = D.e
C, A, S, M = _e.KEY_LEFTCTRL, _e.KEY_LEFTALT, _e.KEY_LEFTSHIFT, _e.KEY_LEFTMETA
WAYS = ("right", "down right", "down", "down left", "left", "up left", "up", "up right")       # clockwise, 45 degrees each

# way: (name, keys or a word for do(), the ring behind it). Letting go picks the name itself, waiting opens the ring behind it.
WINDOW = {"up": ("Fill screen", (M, _e.KEY_UP), None), "down": ("Normal size", (M, _e.KEY_DOWN), None),
          "left": ("Left half", (M, _e.KEY_LEFT), None), "right": ("Right half", (M, _e.KEY_RIGHT), None),
          "up right": ("Next workspace", (M, _e.KEY_PAGEDOWN), None), "up left": ("Previous workspace", (M, _e.KEY_PAGEUP), None),
          "down right": ("Minimize", (M, _e.KEY_H), None), "down left": ("Show desktop", (M, _e.KEY_D), None)}
TABS = {"left": ("Previous tab", (C, _e.KEY_PAGEUP), None), "right": ("Next tab", (C, _e.KEY_PAGEDOWN), None),
        "up": ("New tab", (C, _e.KEY_T), None), "down": ("Close tab", (C, _e.KEY_W), None),
        "up right": ("Copy", (C, _e.KEY_C), None), "down right": ("Paste", (C, _e.KEY_V), None),
        "up left": ("Volume up", (_e.KEY_VOLUMEUP,), None), "down left": ("Volume down", (_e.KEY_VOLUMEDOWN,), None)}
CLICKS = {"up": ("Middle click", (D.MIDDLE, None), None), "left": ("Ctrl + click", (D.LEFT, C), None),
          "right": ("Shift + click", (D.LEFT, S), None), "down": ("Super + click", (D.LEFT, M), None)}
PAGE = {"up": ("Scroll up", "roll", None), "down": ("Scroll down", "roll", None),
        "left": ("Back", (A, _e.KEY_LEFT), None), "right": ("Forward", (A, _e.KEY_RIGHT), None),
        "up left": ("Grab", "grab", None), "down right": ("Right click", (D.RIGHT, None), CLICKS),
        "up right": ("All windows", (M,), WINDOW), "down left": ("Next tab", (C, _e.KEY_PAGEDOWN), TABS)}


def direction(dx, dy, was=None):
    """One of the 8 ways. The four straight ones are a little wider, and the current one is sticky at its edges."""
    a = math.degrees(math.atan2(dy, dx)) % 360
    def off(i):
        return abs((a - 45 * i + 180) % 360 - 180) - (2.5 if i % 2 == 0 else -2.5) - (7 if WAYS[i] == was else 0)
    return WAYS[min(range(8), key=off)]


def gap(s, cfg):
    """Thumb to the nearest of the two first fingertips that is out. A curled finger always lies near the thumb."""
    return min((p for p, r in zip(s.pinch, s.reach[:2]) if r > cfg["pinch_reach"]), default=9.0)


class Grip:
    """One hand's pinch: when it closes and opens, and which way it is pulled. Distances in palm lengths."""
    def __init__(self, cfg):
        self.cfg, self.on, self.n, self.ready, self.seen = cfg, False, 0, False, None
        self.rolling = self.shown = self.spent = self.out = False
        self.menu, self.hot, self.back = PAGE, None, None    # back: the choice whose second ring is open

    def read(self, s, speed):
        """Returns "down", "up" or None."""
        c, r = self.cfg, gap(s, self.cfg)
        if self.on:
            self.n = self.n + 1 if r > c["open"] else 0
            if self.n < 2:
                return None                                  # one odd frame does not let go
            self.on, self.n, self.ready = False, 0, True
            return "up"
        self.ready = self.ready or r > c["open"]
        touching = r < c["close"] and not s.fist and speed < c["max_click_speed"]
        self.n = self.n + 1 if touching and self.ready else 0
        if self.n < 2 and not (self.n and r < 0.7 * c["close"]):
            return None
        self.on, self.n = True, 0
        return "down"

    def start(self, at, now, menu):
        self.at, self.t, self.menu, self.hot, self.hot_t = at, now, menu, None, now
        self.rolling = self.shown = self.spent = self.out = False
        self.back = None

    def pull(self, pos, now):
        """Follows the closed hand. Returns how far it is from where it closed, as (dx, dy)."""
        c = self.cfg
        dx, dy = pos[0] - self.at[0], pos[1] - self.at[1]
        if self.n or self.rolling:
            return dx, dy                                    # the hand is opening: keep the last choice
        far = math.hypot(dx, dy)
        hot = direction(dx, dy, self.hot) if far > c["pull"] * (0.8 if self.hot else 1) else None
        if hot not in self.menu:
            hot = None
        if hot != self.hot:
            self.hot, self.hot_t = hot, now
        self.out = self.out or hot is not None
        self.shown = self.shown or now - self.t > c["show_s"]
        item = self.menu.get(hot)
        if item and item[1] == "roll" and now - self.hot_t > c["roll_s"]:
            self.rolling, self.shown = True, False
        elif item and item[2] and now - self.hot_t > c["show_s"]:
            self.at, self.menu, self.hot, self.hot_t, self.shown = pos, item[2], None, now, True
            self.back, self.out = item, False                # letting go right here still does the first choice
        return dx, dy


class Ring(Gestures):
    """Same way in and out as Gestures, so the rest of the program does not care which one runs."""
    IDLE = "Pinch once to start"

    def _clear(self):
        super()._clear()
        self.grip, self.awake, self.view = Grip(self.cfg), False, None

    def __init__(self, cfg, *rest):
        super().__init__(cfg, *rest)
        self.other, self.other_pos, self.label = Grip(cfg), None, self.IDLE

    def lost(self, now):
        super().lost(now)
        if self.seen is None:
            self.label = self.IDLE

    def frame(self, hand, size, t, now):
        c, s = self.cfg, Shape(hand)
        (w, h), (kx, ky) = size, s.knuckles
        if s.palm < c["min_palm"] * w or not (0 <= kx < w and 0 <= ky < h):
            return self.lost(now)
        x, y, _ = self._track(s, s.knuckles, w, t, now)      # knuckles: a pinch hardly moves them
        r, g = gap(s, c), self.grip
        self.closing, self.last_gap = self.last_gap - r > c["closing"] and r < c["near"], r
        change = g.read(s, self.speed)
        pos = (self.pos[0] / (self.scale * self.palm), self.pos[1] / (self.scale * self.palm))
        self.view = None
        if not self.awake:                                   # a hand that only passes by moves nothing
            if change == "up":
                self.awake = True
                self._event("Ready")
            return
        if self.button is not None:                          # grabbed: carry it, the next pinch drops it
            if change == "down":
                self._release()
                g.start(pos, now, PAGE)
                g.spent = True
                self._event("Dropped")
            return self._steer(x, y, t, 0.0)
        if change == "down":
            g.start(pos, now, PAGE)
            with self.out.lock:
                self.p.lift()                                # the cursor waits where it is
        if g.on and self.other.on:
            g.spent = self.other.spent = True
            with self.out.lock:
                self.out.halt()
            apart = math.dist((self.pos[0] / self.scale, self.pos[1] / self.scale), self.other_pos) / self.palm
            return self._zoom(max(apart, 0.3), now, 9.0)
        if self.ctrl or self.zoom_ref:
            self._stop_motion()
        if g.on and not g.spent:
            dx, dy = g.pull(pos, now)
            if g.rolling:                                    # further is faster, as with a joystick
                v = min(1.0, max(0.0, abs(dy) - 0.6 * c["pull"]) / c["roll_full"])
                with self.out.lock:
                    self.out.coast, self.out.scroll_v = False, [math.copysign(c["roll_max"] * v ** 1.3, -dy), 0.0]
            self._show(g)
        elif change == "up":
            with self.out.lock:
                self.out.halt()
            if not (g.spent or g.rolling):
                self._pick(g, now)
            self.aim.clear()
            self.label = self.label if self.events else "Move"
        elif not g.on:
            self._steer(x, y, t, 1.0 if self.closing or r < 1.15 * c["close"] or s.fist else 0.0)

    def resting(self):
        return 1 if self.awake or self.grip.n or self.grip.on or self.speed > 2 else 2

    def _steer(self, x, y, t, hold):
        with self.out.lock:
            self.out.active = True
            self.p.feed(x, y, t, hold)
            self.aim.append((hold > 0, tuple(self.p.c)))

    def _show(self, g):
        item = g.menu.get(g.hot) or (None if g.out else g.back)
        self.label = item[0] if item else "Let go to cancel" if g.out else "Let go to click"
        if g.shown:
            self.view = (tuple(self.out.pos), {k: v[0] + (" ..." if v[2] else "") for k, v in g.menu.items()}, g.hot)

    def _pick(self, g, now):
        """The hand let go: do what it pointed at."""
        item = g.menu.get(g.hot) or (None if g.out else g.back)
        if item is None:
            if not g.out:                                    # never pulled away from the middle: a click
                self._press(D.LEFT, now)
                self._release()
            return
        name, what, _ = item
        if what == "grab":
            self._press(D.LEFT, now)
            self.free = True
            return self._event("Grabbed, pinch to drop")
        if what == "roll":                                   # let go before it started to scroll: one page
            what = (_e.KEY_PAGEUP if g.hot == "up" else _e.KEY_PAGEDOWN,)
        if what[0] in (D.LEFT, D.RIGHT, D.MIDDLE):
            if what[1]:
                self.dev.key(what[1], True)
            self._press(what[0], now)
            self._release()
            if what[1]:
                self.dev.key(what[1], False)
        else:
            with self.out.lock:
                self.dev.combo(*what)
        self._event(name)

    def second(self, hand, size, t, now):
        """The other hand has the window ring straight away. Call before frame()."""
        o = self.other
        if hand is None:
            if o.seen is not None and now - o.seen > self.cfg["lost_s"]:
                self.other = Grip(self.cfg)
            return
        s = Shape(hand)
        o.seen, self.other_pos = now, (size[0] - s.knuckles[0], s.knuckles[1])
        change, pos = o.read(s, 0.0), (self.other_pos[0] / s.palm, self.other_pos[1] / s.palm)
        if change == "down":
            o.start(pos, now, WINDOW)
            o.spent = not self.awake
        elif o.on and not o.spent:
            o.pull(pos, now)
            if o.hot:
                self.label = o.menu[o.hot][0]
        elif change == "up" and not o.spent and o.hot:
            self._pick(o, now)
