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


def stroke(h, pos, palm, now):
    """One quick stroke of hand h: "left", "right", "up", "down" or None. palm: its length in units of pos."""
    c = h.cfg
    if now < h.quiet or h.cand is not None:
        h.origin, h.sunk = None, False
        return None
    if h.speed < c["flick_speed"]:
        h.origin = pos                 # slow drift is not a flick, so the start follows the hand
        if h.sunk:
            h.origin, h.sunk, h.quiet = None, False, now + c["flick_rest"]
            return "down"
        return None
    if h.origin is None:
        return None                    # a hand that comes into view fast is on its way, not making a stroke
    dx, dy = pos[0] - h.origin[0], pos[1] - h.origin[1]
    big, small = max(abs(dx), abs(dy)), min(abs(dx), abs(dy))
    if big < c["flick"] * palm or big < 1.5 * small:
        return None
    if dy == big:
        h.sunk = True                  # counts when it stops in view, because a hand that is leaving goes down too
        return None
    h.origin, h.quiet = None, now + c["flick_rest"]               # the way back must not fire
    return ("left" if dx < 0 else "right") if abs(dx) > abs(dy) else ("up" if dy < 0 else "down")


_e = D.e
# What the second hand adds to a click or drag of the first, by finger count.
WITH = {1: (_e.KEY_LEFTCTRL, "Ctrl"), 2: (_e.KEY_LEFTSHIFT, "Shift"), 3: (_e.KEY_LEFTMETA, "Super")}
# What a stroke of the second hand does.
STROKES = {
    (1, "left"): ("Previous tab", _e.KEY_LEFTCTRL, _e.KEY_PAGEUP), (1, "right"): ("Next tab", _e.KEY_LEFTCTRL, _e.KEY_PAGEDOWN),
    (1, "up"): ("Volume up", _e.KEY_VOLUMEUP), (1, "down"): ("Volume down", _e.KEY_VOLUMEDOWN),
    (2, "left"): ("Back", _e.KEY_LEFTALT, _e.KEY_LEFT), (2, "right"): ("Forward", _e.KEY_LEFTALT, _e.KEY_RIGHT),
    (2, "up"): ("Copy", _e.KEY_LEFTCTRL, _e.KEY_C), (2, "down"): ("Paste", _e.KEY_LEFTCTRL, _e.KEY_V),
    (3, "left"): ("Window to the left half", _e.KEY_LEFTMETA, _e.KEY_LEFT),
    (3, "right"): ("Window to the right half", _e.KEY_LEFTMETA, _e.KEY_RIGHT),
    (3, "up"): ("Window fills the screen", _e.KEY_LEFTMETA, _e.KEY_UP),
    (3, "down"): ("Window back to its size", _e.KEY_LEFTMETA, _e.KEY_DOWN)}


class Second:
    """The second hand. It sets the context while the first one points (Guiard 1987, asymmetric division
    of labor): its thumb clicks where the first hand points, its fingers add a key, its strokes are shortcuts."""
    def __init__(self, cfg):
        self.cfg = cfg
        self.clear()

    def clear(self):
        self.count, self.cand, self.cand_n = 0, None, 0
        self.palm = self.pos = self.origin = None
        self.sunk = False
        self.speed, self.vel, self.last_t = 0.0, (0.0, 0.0), 0.0
        self.quiet, self.seen = 0.0, None
        self.closed, self.ready, self.pinch_n = False, True, 0

    def frame(self, hand, size, t, now):
        """Returns the stroke it just made, or None."""
        c, s = self.cfg, Shape(hand)
        (w, h), (kx, ky) = size, s.knuckles
        if s.palm < c["min_palm"] * w or not (0 <= kx < w and 0 <= ky < h):
            return None
        self.palm = s.palm if self.palm is None else self.palm + 0.15 * (s.palm - self.palm)
        pos, dt = (w - kx, ky), t - self.last_t
        if self.pos is not None and 0 < dt < 0.3:
            self.vel = tuple(v + 0.6 * ((b - a) / dt - v) for v, a, b in zip(self.vel, self.pos, pos))
        else:
            self.vel = (0.0, 0.0)
        self.pos, self.last_t, self.seen = pos, t, now
        self.speed = math.hypot(*self.vel) / self.palm

        gap = min(s.pinch[:min(self.count, 2)]) if self.count in BUTTON else 9.0
        if self.closed:
            if gap > c["open"]:
                self.closed, self.quiet = False, now + c["switch_s"]
            return None
        if gap > c["open"]:
            self.ready = True
        touching = gap < c["close"] and max(s.reach[:min(self.count, 2)]) > c["pinch_reach"] and not s.fist
        self.pinch_n = self.pinch_n + 1 if touching and self.ready and self.speed < c["max_click_speed"] else 0
        if self.pinch_n >= 2:
            self.closed, self.ready, self.pinch_n = True, False, 0
            return None
        if s.count == self.count:
            self.cand, self.cand_n = None, 0
        elif not (self.count in BUTTON and gap < c["near"] and not s.fist):     # not just bending for a tap
            self.cand_n = self.cand_n + 1 if s.count == self.cand else 1
            self.cand = s.count
            if self.cand_n >= (2 if s.sure else 4):
                self.count, self.cand, self.cand_n = s.count, None, 0
                self.quiet, self.origin = now + c["switch_s"], None
        return stroke(self, pos, self.palm, now) if self.count in WITH and gap > c["near"] else None


class Gestures:
    def __init__(self, cfg, pointer, out, dev, screen):
        self.cfg, self.p, self.out, self.dev, self.screen = cfg, pointer, out, dev, screen
        self.label, self.events = IDLE, []
        self.choose = None             # set by the voice side: takes a finger count while a question is open
        self.seen = None
        self.two = Second(cfg)
        self.pair = False              # both hands show two fingers: zoom
        self.by_two = False            # the second hand is holding the button
        self.mod = None                # key held for the current click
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
        self.travel, self.way, self.rest = [0.0, 0.0], None, None
        self.held = self.far = 0.0     # how far the hand is held out in a scroll, and the furthest it was
        self.origin, self.sunk = None, False    # where a stroke began, and whether one went down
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
                if self.mod:
                    self.dev.key(self.mod, False)
            self.button, self.mod, self.by_two = None, None, False

    def _stop_motion(self):
        """Leave the current action cleanly."""
        with self.out.lock:
            v = self.out.scroll_v
            if self.count == 2 and self.held < self.cfg["scroll_hold"] and max(map(abs, v)) > self.cfg["coast_min"]:
                self.out.coast = True  # a flicked page keeps rolling
            else:
                self.out.halt()
            if self.ctrl:
                self.dev.key(D.e.KEY_LEFTCTRL, False)
                self.ctrl = False
        self.origin = self.zoom_ref = None
        self.travel, self.way, self.rest = [0.0, 0.0], None, None
        self.held = self.far = 0.0     # how far the hand is held out in a scroll, and the furthest it was

    def _gap(self, s):
        """Thumb to the nearest raised fingertip."""
        return min(s.pinch[:min(self.count, 2)]) if self.count in BUTTON else 9.0

    # ---- one camera frame ------------------------------------------
    def frame(self, hand, size, t, now):
        """size: picture (w, h). t: when the picture was taken. now: current time."""
        c, s = self.cfg, Shape(hand)
        (w, h), (kx, ky) = size, s.knuckles
        inside = 0 <= kx < w and 0 <= ky < h
        if s.palm < c["min_palm"] * w or not inside:
            return self.lost(now)      # too far away, or guessed outside the picture
        x, y, step = self._track(s, s.anchor, w, t, now)
        r = self._gap(s)
        self.closing = r < 9 and self.last_gap - r > c["closing"]   # thumb and finger are coming together
        self.last_gap = r
        if self._pinch(s, x, y, t, now):
            return
        self._settle(s, now)
        if self.count == 1:
            self._move(s, x, y, t, now)
        elif self.pair:
            apart = math.hypot(self.pos[0] / self.scale - self.two.pos[0], self.pos[1] / self.scale - self.two.pos[1]) / self.palm
            self._zoom(max(apart, 0.3), now, 9.0)
        elif self.count == 2:
            self._scroll(step, now)
        elif self.count == 3:
            self._flick(self.pos, t, now)
        elif self.count == 4:
            self._zoom(self.palm, now, c["zoom_still"])

    def resting(self):
        """How many pictures in a row can be spared: a fist or an open hand controls nothing, so 10 a second are enough.
        The first picture that shows a change brings back full speed."""
        two = self.two
        still = self.count in (0, 4) and self.cand is None and self.button is None and not self.ctrl and self.speed < 2
        return 3 if still and (two is None or two.count in (0, 4) and two.cand is None and not two.closed) else 1

    def _track(self, s, point, w, t, now):
        """Where the hand is and how fast it moves. Returns the point that steers the cursor, in screen px, and the last step."""
        c, (kx, ky) = self.cfg, s.knuckles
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
        if self.pos is not None and gap:
            vx, vy = (pos[0] - self.pos[0]) / gap, (pos[1] - self.pos[1]) / gap
            self.vel = (self.vel[0] + 0.6 * (vx - self.vel[0]), self.vel[1] + 0.6 * (vy - self.vel[1]))
            step = (pos[0] - self.pos[0], pos[1] - self.pos[1])
        else:
            self.vel, step = (0.0, 0.0), (0.0, 0.0)
        self.pos = pos
        self.speed = math.hypot(*self.vel) / (k * self.palm)
        return (w - point[0]) * k, point[1] * k, step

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
                self.out.halt()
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
            if r > c["open"] and not self.by_two:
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
        self._press(BUTTON[self.count], now)
        return True

    def _press(self, button, now, by_two=False):
        """Button down where the cursor is, with the key the second hand asks for."""
        c = self.cfg
        self._stop_motion()
        self.button, self.free, self.down_at = button, False, self.pos
        self.mod, extra = WITH.get(0 if by_two else self.two.count, (None, ""))
        with self.out.lock:
            self.out.halt()
            before = None if by_two else next((q for braking, q in reversed(self.aim) if not braking), None)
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
            if self.mod:
                self.dev.key(self.mod, True)
            self.dev.button(self.button, True)
        self.by_two = by_two
        self._event((extra + " + " if extra else "") + NAMES[button])

    # ---- the second hand -------------------------------------------
    def second(self, hand, size, t, now):
        """Call before frame(), with None when there is only one hand."""
        two, out, was = self.two, self.out, self.two.closed
        if hand is None:
            if two.seen is not None and now - two.seen > self.cfg["lost_s"]:
                two.clear()
        elif self.seen is not None:
            way = two.frame(hand, size, t, now)
            if way and not self.pair and self.button is None:
                name, *keys = STROKES[two.count, way]
                with out.lock:
                    self.dev.combo(*keys)
                self._event(name)
        if two.closed and not was and self.button is None and not self.pair and self.pos is not None:
            if self.choose and self.choose(two.count):
                self._event("Chosen")
            else:
                self._press(BUTTON[two.count], now, by_two=True)
        elif self.by_two and not two.closed:
            self._release()
            with out.lock:
                out.active = self.count == 1
            self.label = LABEL[self.count]
        pair = two.count == 2 and self.count == 2 and self.button is None and not two.closed
        if pair != self.pair:
            self._stop_motion()
            self.pair = pair
            if pair:
                self.label = "Pull apart to zoom"

    # ---- 2 fingers -------------------------------------------------
    def _scroll(self, step, now):
        c = self.cfg
        if now < self.quiet or self.cand is not None:
            return
        # Nothing scrolls until the hand has clearly moved, so raising two fingers is harmless.
        self.travel = [self.travel[0] + step[0], self.travel[1] + step[1]]
        if self.way is None and math.hypot(*self.travel) < c["start"] * self.palm * self.scale:
            return
        # The first move picks one direction. Hold the hand out there and the page keeps going, further is
        # faster. Bringing it back a little stops the page and never scrolls back, so strokes work too.
        # A short pause there lets you pick a new direction.
        v, dead = self.vel, c["scroll_dead"]
        if self.rest is None or math.dist(self.pos, self.rest) > c["start"] * self.palm * self.scale:
            self.rest, self.moved_at = self.pos, now         # by distance, because a still hand shakes fast but not far
        elif now - self.moved_at > c["scroll_turn"] and self.held < c["scroll_hold"]:
            self.way, self.travel, self.held, self.far = None, [0.0, 0.0], 0.0, 0.0
        if self.way is None and math.hypot(*v) > dead:
            i = 0 if abs(self.travel[0]) > abs(self.travel[1]) else 1
            self.way = i, math.copysign(1, self.travel[i])
            self.held = self.far = abs(self.travel[i]) / (self.palm * self.scale)
        # Content follows the hand: hand up moves the page up. 120 units = one wheel notch.
        goal = [0.0, 0.0]
        if self.way:
            i, sign = self.way
            self.held += step[i] * sign / (self.palm * self.scale)
            self.far = max(self.far, self.held)
            if self.held < self.far - c["start"]:
                self.held = self.far = 0.0
                self.rest, self.moved_at = self.pos, now
            pull = min(1.0, max(0.0, self.held - c["scroll_hold"] / 2) / 0.6) if self.held > c["scroll_hold"] else 0.0
            goal[1 - i] = max(c["scroll_gain"] * max(0.0, v[i] * sign - dead), c["scroll_max"] * pull ** 1.3) * (sign if i else -sign)
        with self.out.lock:
            self.out.coast, self.out.scroll_v = False, goal

    # ---- 3 fingers -------------------------------------------------
    def _flick(self, pos, t, now):
        way = stroke(self, pos, self.palm * self.scale, now)
        if not way:
            return
        e, m = D.e, D.e.KEY_LEFTMETA
        keys, name = {"left": ((m, e.KEY_PAGEDOWN), "Next workspace"), "right": ((m, e.KEY_PAGEUP), "Previous workspace"),
                      "up": ((m,), "Overview"), "down": ((m, e.KEY_D), "Show desktop")}[way]
        with self.out.lock:
            self.dev.combo(*keys)
        self._event(name)

    # ---- open hand -------------------------------------------------
    def _zoom(self, size, now, still):
        """size: of the hand, or the distance between two hands. Growing zooms in."""
        c = self.cfg
        if now < self.quiet or self.zoom_ref is None or self.speed > still:
            if not self.ctrl:
                self.zoom_ref, self.zoom_sent = size, 0
                return
        grow = math.log(size / self.zoom_ref)
        if not self.ctrl:
            if abs(grow) < c["zoom_start"]:
                self.zoom_ref *= math.exp(0.03 * grow)            # forget slow drift
                return
            self.zoom_ref *= math.exp(math.copysign(c["zoom_start"], grow))
            grow = math.log(size / self.zoom_ref)
            self.ctrl = True
            with self.out.lock:
                self.dev.key(D.e.KEY_LEFTCTRL, True)
            self._event("Zoom")
        notches = round(grow / c["zoom_step"])
        if notches != self.zoom_sent:
            with self.out.lock:
                self.dev.wheel(120 * (notches - self.zoom_sent))
            self.zoom_sent = notches
