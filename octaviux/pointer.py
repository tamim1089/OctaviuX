"""Turning a shaky 30 fps hand position into a steady 125 Hz cursor.

Four small steps, each from a published method:
1. One Euro filter (Casiez, Roussel, Vogel, CHI 2012): smooth when slow, fast when fast.
2. Absolute mapping with lower gain at low speed (Koenig et al., "Adaptive Pointing",
   INTERACT 2009): quick reach, fine control near the target.
3. Partial latency compensation: aim a little ahead using current speed. Only partly,
   because full prediction overshoots (Nancel et al., UIST 2018).
4. A 125 Hz output thread, so the cursor glides between camera frames.
"""
import math
import threading
import time
from collections import deque


class Shake:
    """Measures how much the tracking shakes on this camera, in this light, right now.

    A hand cannot reverse within 1/30 s, so what is left of three positions in a row after taking
    out a straight line is tracking error. The 35% point ignores the frames where you really turn."""
    def __init__(self, start=2.0):
        self.p, self.d, self.size = deque(maxlen=3), deque(maxlen=60), start

    def __call__(self, x, y):
        self.p.append((x, y))
        if len(self.p) == 3:
            a, b, c = self.p
            self.d += [abs(a[0] - 2 * b[0] + c[0]), abs(a[1] - 2 * b[1] + c[1])]
            if len(self.d) >= 30:
                now = sorted(self.d)[int(0.35 * len(self.d))] / (0.4538 * math.sqrt(6))
                self.size += 0.1 * (min(15.0, max(0.2, now)) - self.size)
        return self.size


class OneEuro:
    """The filter, plus two things that follow the measured shake: speed that is only shake does not
    open the filter, and a still hand must leave a small circle before the cursor moves."""
    def __init__(self, mincut, beta, dcut=1.5, calm=0.0):
        self.mincut, self.beta, self.dcut, self.calm = mincut, beta, dcut, calm
        self.shake, self.out = Shake(), None
        self.x = None
        self.dx = (0.0, 0.0)

    @staticmethod
    def _a(cut, dt):
        r = 2 * math.pi * cut * dt
        return r / (r + 1)

    def __call__(self, x, y, dt):
        if self.x is None:
            self.x, self.dx, self.out = (x, y), (0.0, 0.0), (x, y)
            self.shake.p.clear()
            self.shake(x, y)
            return self.x
        s = self.calm * self.shake(x, y)
        a = self._a(self.dcut, dt)
        px, py = self.x
        dx = self.dx[0] + a * ((x - px) / dt - self.dx[0])
        dy = self.dx[1] + a * ((y - py) / dt - self.dx[1])
        self.dx = (dx, dy)
        still = 2 * s * math.sqrt(2) / dt * math.sqrt(a / (2 - a))            # speed that shake alone would show
        a = self._a(self.mincut + self.beta * max(0.0, math.hypot(dx, dy) - still), dt)
        self.x = (px + a * (x - px), py + a * (y - py))
        r = 1.6 * s * math.sqrt(a / (2 - a))                                  # what is left of the shake
        gap = math.dist(self.x, self.out)
        if gap > r:
            k = 1 - r / gap
            self.out = (self.out[0] + k * (self.x[0] - self.out[0]), self.out[1] + k * (self.x[1] - self.out[1]))
        return self.out

    def reset(self):
        self.x = None


def precision_gain(speed, cfg):
    """How much of the hand's movement reaches the cursor. speed is in screen px/s.

    Slow hand: slow_gain (fine control). Fast hand: 1.0 (full reach).
    """
    t = (speed - cfg["slow_speed"]) / (cfg["fast_speed"] - cfg["slow_speed"])
    t = min(1.0, max(0.0, t))
    t = t * t * (3 - 2 * t)
    return cfg["slow_gain"] + (1 - cfg["slow_gain"]) * t


class Pointer:
    """Feed hand positions (0..1 inside the control box), read screen pixels."""

    def __init__(self, cfg, screen):
        self.cfg, (self.w, self.h) = cfg, screen
        self.f = OneEuro(cfg["mincut"], cfg["beta"], calm=cfg["calm"])
        self.c = [self.w / 2, self.h / 2]
        self.v = (0.0, 0.0)
        self.t = 0.0
        self.last = None
        self.off = [0.0, 0.0]          # hand position + off = where the hand points on screen

    def lift(self):
        """Hand gone: forget the history but leave the cursor where it is."""
        self.f.reset()
        self.last = None
        self.v = (0.0, 0.0)

    def feed(self, x, y, t, hold=0.0, home=None):
        """x, y: hand position in screen pixels, any origin. t: when the picture was taken.

        hold 0 = free, 1 = frozen (used while a pinch closes so the click lands on target).
        home: where a second, less steady sensor says you point. Fast moves then end there, so x and y may drift.
        """
        dt = min(0.2, max(1e-3, t - self.t)) if self.last else 1 / 30
        self.t = t
        x, y = self.f(x, y, dt)
        if self.last is None:                    # hand just arrived: start from the cursor, no jump
            self.last = (x, y)
            self.off = [self.c[0] - x, self.c[1] - y]
            self.v = (0.0, 0.0)
            return
        d = (x - self.last[0], y - self.last[1])
        self.last = (x, y)
        step = math.hypot(*d)
        g = precision_gain(step / dt, self.cfg) * (1 - hold)
        # Slow moves open a gap between hand and cursor. Close it only while moving fast
        # and only in the direction of travel, when the eye does not notice.
        k = max(0.0, (g - self.cfg["slow_gain"]) / (1 - self.cfg["slow_gain"] + 1e-9))
        k *= 1 - math.exp(-step / self.cfg["recover_px"])
        v = [0.0, 0.0]
        for i, (h, lim) in enumerate(((x, self.w - 1.0), (y, self.h - 1.0))):
            tgt = h + self.off[i]
            if not 0 <= tgt <= lim:              # pushed past the edge: re-anchor there
                self.off[i] += min(lim, max(0.0, tgt)) - tgt
                tgt = h + self.off[i]
            if home:
                tgt = min(lim, max(0.0, home[i]))
            old = self.c[i]
            c = old + g * d[i]
            if (tgt - c) * d[i] > 0:
                c += k * (tgt - c)
            self.c[i] = min(lim, max(0.0, c))
            v[i] = (self.c[i] - old) / dt
        self.v = tuple(v)

    def at(self, now):
        """Cursor position to show at time now, led by the current speed."""
        lead = min(max(0.0, now - self.t), self.cfg["max_lead"]) * self.cfg["lead"]
        fade = self.cfg["lead_speed"] + 60 * self.cfg["calm"] * self.f.shake.size      # do not predict from shake
        lead *= min(1.0, math.hypot(*self.v) / fade)
        return (min(self.w - 1.0, max(0.0, self.c[0] + self.v[0] * lead)),
                min(self.h - 1.0, max(0.0, self.c[1] + self.v[1] * lead)))


class Output(threading.Thread):
    """125 Hz loop: glides the cursor and runs scroll momentum."""

    def __init__(self, pointer, device, cfg):
        super().__init__(daemon=True)
        self.p, self.dev, self.cfg = pointer, device, cfg
        self.lock = threading.Lock()
        self.active = False
        self.running = True
        self.scroll_v = [0.0, 0.0]     # wheel units per second, 120 = one notch
        self.flow = [0.0, 0.0]         # what the page really does: eases towards scroll_v
        self.coast = False
        self.rem = [0.0, 0.0]
        self.pos = (pointer.c[0], pointer.c[1])
        self.trail = deque(maxlen=250)     # the last 2 s of (time, position), for words spoken while pointing

    def run(self):
        period, prev = 1 / 125, time.monotonic()
        nxt = prev
        while self.running:
            if not (self.active or any(self.scroll_v) or any(self.flow)):
                time.sleep(0.016)              # nothing to move
                nxt = prev = time.monotonic()
                continue
            nxt += period
            time.sleep(max(0.0, nxt - time.monotonic()))
            now = time.monotonic()
            if now - nxt > 0.1:
                nxt = now
            self.step(now, now - prev)
            prev = now

    def step(self, now, dt):
        with self.lock:
            if self.active:
                tx, ty = self.p.at(now)
                a = 1 - math.exp(-dt / self.cfg["glide"])
                self.pos = (self.pos[0] + a * (tx - self.pos[0]), self.pos[1] + a * (ty - self.pos[1]))
                self.dev.move(*self.pos)
                self.trail.append((now, self.pos))
            if any(self.scroll_v) or any(self.flow):
                out, a = [], 1 - math.exp(-dt / self.cfg["scroll_ease"])
                for i in (0, 1):
                    self.flow[i] += a * (self.scroll_v[i] - self.flow[i])
                    if not self.scroll_v[i] and abs(self.flow[i]) < 12:
                        self.flow[i] = 0.0
                    self.rem[i] += self.flow[i] * dt
                    n = int(self.rem[i])
                    self.rem[i] -= n
                    out.append(n)
                self.dev.wheel(*out)
                if self.coast:
                    k = math.exp(-dt / self.cfg["scroll_coast"])
                    self.scroll_v = [s * k if abs(s) > 40 else 0.0 for s in self.scroll_v]

    def halt(self):
        """The page stops now. Call with the lock held."""
        self.coast, self.scroll_v, self.flow = False, [0.0, 0.0], [0.0, 0.0]

    def where(self, t):
        """Where the cursor was at time t."""
        return next((p for at, p in reversed(self.trail) if at <= t), self.trail[0][1] if self.trail else self.pos)

    def snap(self):
        """Send the exact current position, used right before a click."""
        self.dev.move(*self.pos)
