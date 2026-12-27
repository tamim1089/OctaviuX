"""Finger count picks the action, hand motion does it. Same idea as a touchpad:

1 finger moves the cursor, 2 scroll, 3 flick between workspaces, an open hand rests
(push or pull it to zoom). Tapping the thumb to the fingertips clicks: with 1 finger up
it is a left click, 2 a right click, 3 a middle click.
"""
import math
from collections import deque

from . import device as D

TIPS, KNUCKLES = (8, 12, 16, 20), (5, 9, 13, 17)
BUTTON = {1: D.LEFT, 2: D.RIGHT, 3: D.MIDDLE}
NAMES = {D.LEFT: "Click", D.RIGHT: "Right click", D.MIDDLE: "Middle click"}
LABEL = {0: "Rest", 1: "Move", 2: "Scroll", 3: "Flick", 4: "Rest"}
IDLE = "Raise one finger"


def _d(a, b):
    return math.dist(a, b)


class Shape:
    """Finger count and pinch distances in palm lengths, so camera distance does not matter."""

    def __init__(self, hand):
        w, p = hand.world.tolist(), hand.pts.tolist()
        size = max(_d(w[0], w[9]), 1.4 * _d(w[5], w[17]), 1e-6)
        self.reach = r = [_d(w[t], w[0]) / max(_d(w[k], w[0]), 1e-6) for t, k in zip(TIPS, KNUCKLES)]
        self.pinch = [_d(w[4], w[t]) / size for t in TIPS[:3]]
        self.palm = max(_d(p[0], p[9]), 1.4 * _d(p[5], p[17]), 1.0)
        up = [v > 1.25 for v in r]
        # Without the index finger up it is not one of our gestures, so it counts as rest.
        self.count = sum(up) if up[0] else 0
        self.sure = min(abs(v - 1.25) for v in r) > 0.15
        self.fist = max(r) < 1.05
        # Half fingertip, half knuckles: pointing with the wrist works, and a pinch barely moves it.
        kx = sum(p[k][0] for k in KNUCKLES) / 4
        ky = sum(p[k][1] for k in KNUCKLES) / 4
        self.knuckles = (kx, ky)
        self.anchor = ((kx + p[8][0]) / 2, (ky + p[8][1]) / 2)


class Gestures:
    def __init__(self, cfg, pointer, out, dev, screen):
        self.cfg, self.p, self.out, self.dev, self.screen = cfg, pointer, out, dev, screen
        self.label, self.events = IDLE, []
        self.choose = None             # set by the voice side: takes a finger count while a question is open
        self.seen = None
        self.tap_t, self.tap_at = -9.0, (0.0, 0.0)     # the last click, for double clicks
        self._clear()

    def _clear(self):
        self.count = 0                 # the settled finger count
        self.cand, self.cand_n = None, 0
        self.button = None
        self.pinch_n = 0
        self.last_gap, self.closing = 0.0, False
        self.ready = True              # a pinch must open before it can click again
        self.palm = self.scale = None
        self.pos = None                # knuckles last frame, screen px
        self.speed = 0.0               # palm lengths per second
        self.vel = (0.0, 0.0)
        self.aim = deque(maxlen=8)     # recent cursor positions, to undo the pinch's own nudge
        self.quiet = 0.0
        self.travel = [0.0, 0.0]
        self.origin = None
        self.zoom_ref = None
        self.ctrl = False

    def _event(self, name):
        self.events.append(name)
        self.label = name

    # ---- hand gone -------------------------------------------------
    def lost(self, now):
        if self.seen is None or now - self.seen < self.cfg["lost_s"]:
            return                     # a short dropout: keep everything, including a drag
        self._stop_motion()
        self._release()
        with self.out.lock:
            self.out.active = False
            self.p.lift()
        self._clear()
        self.seen, self.label = None, IDLE

    def _release(self):
        if self.button is not None:
            with self.out.lock:
                self.dev.button(self.button, False)
            self.button = None

    def _stop_motion(self):
        """Leave the current action cleanly."""
        with self.out.lock:
            v = self.out.scroll_v
            if self.count == 2 and max(map(abs, v)) > self.cfg["coast_min"]:
                self.out.coast = True  # a flicked page keeps rolling
            else:
                self.out.scroll_v = [0.0, 0.0]
            if self.ctrl:
                self.dev.key(D.e.KEY_LEFTCTRL, False)
                self.ctrl = False
        self.origin = self.zoom_ref = None
        self.travel = [0.0, 0.0]

    def _gap(self, s):
        """Thumb to the nearest raised fingertip."""
        return min(s.pinch[:min(self.count, 2)]) if self.count in BUTTON else 9.0

    # ---- one camera frame ------------------------------------------
    def frame(self, hand, size, t, now):
        """size: picture (w, h). t: when the picture was taken. now: current time."""
        c, s = self.cfg, Shape(hand)
        w, h = size
        kx, ky = s.knuckles
        inside = 0 <= kx < w and 0 <= ky < h
        if s.palm < c["min_palm"] * w or not inside:
            return self.lost(now)      # too far away, or guessed outside the picture
        gap = None if self.seen is None else t - self.last_t
        self.seen, self.last_t = now, t

        self.palm = s.palm if self.palm is None else self.palm + 0.15 * (s.palm - self.palm)
        want = self.screen[0] / (c["travel"] * self.palm)
        if self.scale is None or not 0.8 < self.scale / want < 1.25:
            self.scale, self.pos = want, None
            with self.out.lock:
                self.p.lift()
        k = self.scale
        pos = ((w - kx) * k, ky * k)   # mirrored, so your right is the screen's right
        x, y = (w - s.anchor[0]) * k, s.anchor[1] * k
        if self.pos is not None and gap:
            vx, vy = (pos[0] - self.pos[0]) / gap, (pos[1] - self.pos[1]) / gap
            self.vel = (self.vel[0] + 0.6 * (vx - self.vel[0]), self.vel[1] + 0.6 * (vy - self.vel[1]))
            step = (pos[0] - self.pos[0], pos[1] - self.pos[1])
        else:
            self.vel, step = (0.0, 0.0), (0.0, 0.0)
        self.pos = pos
        self.speed = math.hypot(*self.vel) / (k * self.palm)

        r = self._gap(s)
        self.closing = r < 9 and self.last_gap - r > c["closing"]   # thumb and finger are coming together
        self.last_gap = r
        if self._pinch(s, x, y, t, now):
            return
        self._settle(s, now)
        if self.count == 1:
            self._move(s, x, y, t, now)
        elif self.count == 2:
            self._scroll(step, now)
        elif self.count == 3:
            self._flick(pos, t, now)
        elif self.count == 4:
            self._zoom(s, now)

    # ---- finger count ----------------------------------------------
    def _settle(self, s, now):
        """Accept a new count after 2 clear frames, or 4 unclear ones."""
        if s.count == self.count:
            self.cand, self.cand_n = None, 0
            return
        # Only the raised fingers count here: in a V sign the thumb rests on the ring finger.
        if self.count in BUTTON and not s.fist and (self.closing or self._gap(s) < self.cfg["near"]):
            return                     # fingers bend on the way to a pinch: keep the count
        self.cand_n = self.cand_n + 1 if s.count == self.cand else 1
        self.cand = s.count
        if self.cand_n < (2 if s.sure else 4):
            return
        self._stop_motion()
        self.count, self.cand, self.cand_n = s.count, None, 0
        self.quiet = now + self.cfg["switch_s"]
        self.aim.clear()
        with self.out.lock:
            self.p.lift()
            self.out.active = self.count == 1
            if self.count == 2:
                self.out.coast, self.out.scroll_v = False, [0.0, 0.0]
        self.label = LABEL[self.count]

    # ---- 1 finger --------------------------------------------------
    def _move(self, s, x, y, t, now):
        c = self.cfg
        hold = min(1.0, max(0.0, (c["near"] - s.pinch[0]) / (c["near"] - c["close"])))
        if self.closing or self.cand is not None or now < self.quiet:
            hold = 1.0                 # fingers are changing: do not let that move the cursor
        with self.out.lock:
            self.p.feed(x, y, t, hold)
            self.aim.append((hold > 0, tuple(self.p.c)))

    # ---- thumb taps ------------------------------------------------
    def _pinch(self, s, x, y, t, now):
        """Returns True while a button is down."""
        c = self.cfg
        if self.button is not None:
            r = s.pinch[0] if self.button == D.LEFT else min(s.pinch[:2])
            if r > c["open"]:
                self._release()
                with self.out.lock:
                    self.out.active = self.count == 1
                self.quiet = now + c["switch_s"]
                self.label = LABEL[self.count]
                self.aim.clear()
                return True
            if not self.free and _d(self.pos, self.down_at) > c["drag"] * self.palm * self.scale:
                self.free = True
                if self.button == D.LEFT:
                    self._event("Drag")
            with self.out.lock:
                self.out.active = True
                self.p.feed(x, y, t, 0.0 if self.free else 1.0)
            return True
        if self.count not in BUTTON:
            return False
        fingers = range(min(self.count, 2))
        r = self._gap(s)
        if r > c["open"]:
            self.ready = True
        # A fist also brings thumb and fingertips together, but its fingertips touch the palm.
        touching = r < c["close"] and max(s.reach[i] for i in fingers) > c["pinch_reach"] and not s.fist
        if not touching or not self.ready or self.speed > c["max_click_speed"]:
            self.pinch_n = 0
            return False
        self.pinch_n += 1
        if self.pinch_n < 2 and r > 0.7 * c["close"]:
            return False               # a borderline pinch needs a second frame
        self.pinch_n, self.ready = 0, False
        if self.choose and self.choose(self.count):   # a question is open: this many fingers is the answer
            self.quiet = now + c["switch_s"]
            self._event("Chosen")
            return False
        self._stop_motion()
        self.button, self.free, self.down_at = BUTTON[self.count], False, self.pos
        with self.out.lock:
            self.out.scroll_v = [0.0, 0.0]
            before = next((q for braking, q in reversed(self.aim) if not braking), None)
            if before and _d(before, self.p.c) < c["undo_px"]:
                self.p.c = list(before)
                self.p.v = (0.0, 0.0)
                self.out.pos = before
            # Desktops only accept a double click within about 5 px, so the second tap lands on the first.
            if now - self.tap_t < 0.5 and _d(self.tap_at, self.p.c) < 50:
                self.p.c = list(self.tap_at)
                self.p.v = (0.0, 0.0)
                self.out.pos = self.tap_at
            self.tap_t, self.tap_at = now, tuple(self.p.c)
            self.out.snap()
            self.dev.button(self.button, True)
        self._event(NAMES[self.button])
        return True

    # ---- 2 fingers -------------------------------------------------
    def _scroll(self, step, now):
        c = self.cfg
        if now < self.quiet or self.cand is not None:
            return
        # Nothing scrolls until the hand has clearly moved, so raising two fingers is harmless.
        self.travel = [self.travel[0] + step[0], self.travel[1] + step[1]]
        if math.hypot(*self.travel) < c["start"] * self.palm * self.scale:
            return
        vx, vy = self.vel
        if abs(vx) > 1.5 * abs(vy):
            vy = 0.0
        else:
            vx = 0.0
        # Content follows the hand: hand up moves the page up. 120 units = one wheel notch.
        g, dead = c["scroll_gain"] * 1.2, c["scroll_dead"]
        with self.out.lock:
            self.out.coast = False
            self.out.scroll_v = [g * v if abs(v) > dead else 0.0 for v in (vy, -vx)]

    # ---- 3 fingers -------------------------------------------------
    def _flick(self, pos, t, now):
        c = self.cfg
        if now < self.quiet or self.cand is not None:
            self.origin = None
            return
        if self.origin is None or self.speed < c["flick_speed"]:
            self.origin = pos          # slow drift is not a flick, so the start follows the hand
            return
        dx, dy = pos[0] - self.origin[0], pos[1] - self.origin[1]
        big, small = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
        if big < c["flick"] * self.palm * self.scale or big < 1.5 * small:
            return
        e, m = D.e, D.e.KEY_LEFTMETA
        keys, name = (((m, e.KEY_PAGEDOWN), "Next workspace") if dx < 0 else ((m, e.KEY_PAGEUP), "Previous workspace")
                      ) if abs(dx) > abs(dy) else (((m,), "Overview") if dy < 0 else ((m, e.KEY_D), "Show desktop"))
        with self.out.lock:
            self.dev.combo(*keys)
        self._event(name)
        self.origin, self.quiet = None, now + c["flick_rest"]     # the way back must not fire

    # ---- open hand -------------------------------------------------
    def _zoom(self, s, now):
        c = self.cfg
        if now < self.quiet or self.zoom_ref is None or self.speed > c["zoom_still"]:
            if not self.ctrl:
                self.zoom_ref, self.zoom_sent = self.palm, 0
                return
        grow = math.log(self.palm / self.zoom_ref)
        if not self.ctrl:
            if abs(grow) < c["zoom_start"]:
                self.zoom_ref *= math.exp(0.03 * grow)            # forget slow drift
                return
            self.zoom_ref *= math.exp(math.copysign(c["zoom_start"], grow))
            grow = math.log(self.palm / self.zoom_ref)
            self.ctrl = True
            with self.out.lock:
                self.dev.key(D.e.KEY_LEFTCTRL, True)
            self._event("Zoom")
        notches = round(grow / c["zoom_step"])
        if notches != self.zoom_sent:
            with self.out.lock:
                self.dev.wheel(120 * (notches - self.zoom_sent))
            self.zoom_sent = notches
