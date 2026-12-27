"""Your head moves the cursor, your mouth is the button, tilting scrolls.

Why the head: pointing with it was faster and more exact than with a finger in the air (1.99 against
1.46 bits/s, 4.9% against 12.8% errors, Belkacem et al. 2019), and no arm has to stay up.
Why the mouth: 6% errors against 21% for raised eyebrows (Gizatdinova et al. 2012).
The button works like a phone screen: tap, hold, or hold and move.
"""
import math
import subprocess
import threading
import time
from collections import deque

from . import device as D

IDLE = "Look at the screen"
# How far the nose travels per degree, in distances between the eyes. Measured on two people talking.
TURN, NOD = 0.022, 0.018

ASK = """
import time
from gi.repository import Gio
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
n = "org.gnome.Mutter.IdleMonitor"
while True:
    r = bus.call_sync(n, "/org/gnome/Mutter/IdleMonitor/Core", n, "GetIdletime", None, None, 0, 1000, None)
    print(time.monotonic() - r.unpack()[0] / 1000, flush=True)
    time.sleep(0.1)
"""


class Touched(threading.Thread):
    """When you last used the real mouse or keyboard. GNOME tells the time of the last input of any
    kind, so an input that is newer than the last one we sent came from you."""

    def __init__(self, dev):
        super().__init__(daemon=True)
        self.dev, self.at = dev, -9.0
        try:
            self.p = subprocess.Popen(["/usr/bin/python3", "-I", "-c", ASK], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            self.start()
        except OSError:
            self.p = None                      # no GNOME: the head then never steps aside by itself

    def run(self):
        for line in self.p.stdout:
            t = float(line)
            if t > self.dev.sent + 0.15:                # the desktop may take a moment to pass our own on
                self.at = t

    def close(self):
        if self.p:
            self.p.kill()
            self.p.wait()


class Head:
    def __init__(self, cfg, pointer, out, dev, screen):
        self.cfg, self.p, self.out, self.dev, self.screen = cfg, pointer, out, dev, screen
        self.label, self.events = IDLE, []
        self.talking = self.asleep = lambda: False       # set by the voice side
        self.touched = lambda: -9.0                      # when the real mouse or keyboard was last used
        self.rest, self.n = None, 0                      # your usual turn, nod and tilt
        self.tap_t, self.tap_at = -9.0, (0.0, 0.0)
        self._clear()

    def _clear(self):
        self.seen = self.size = self.scale = None
        self.button = None
        self.lips, self.still_t = deque(maxlen=12), -9.0  # how far the mouth was open lately, and when it last kept still
        self.open_t, self.void, self.base = None, True, None
        self.spot = (0.0, 0.0)
        self.rolling, self.tilted, self.level_t = False, 0, 0.0
        self.anchor, self.moved_at = None, -99.0         # last place you moved to on purpose, and when

    def _event(self, name):
        self.events.append(name)
        self.label = name

    @property
    def parked(self):
        """True until you move your head on purpose. A parked head moves and clicks nothing."""
        return self.seen is None or self.seen - self.moved_at > self.cfg["park_s"]

    def second(self, *_):
        pass                                             # only hands come in twos

    def lost(self, now):
        if self.seen is None or now - self.seen < self.cfg["lost_s"]:
            return
        self._let_go()
        self._clear()
        self.label = IDLE

    def _let_go(self):
        with self.out.lock:
            if self.button is not None:
                self.dev.button(self.button, False)
            self.out.halt()
            self.out.active = False
            self.p.lift()
        self.button, self.rolling, self.moved_at = None, False, -99.0
        self.void = True                                 # an open mouth must close before it counts

    def _place(self, at):
        """Cursor to a spot it was at before. Call with the lock held."""
        self.p.c, self.p.v = list(at), (0.0, 0.0)
        self.p.lift()
        self.out.pos = tuple(at)
        self.out.snap()

    # ---- one camera frame ------------------------------------------
    def frame(self, f, size, t, now):
        """size: picture (w, h). t: when the picture was taken. now: current time."""
        c = self.cfg
        dt = min(0.2, t - self.last_t) if self.seen is not None else 1 / 30
        self.seen, self.last_t = now, t
        self.size = f.size if self.size is None else self.size + 0.1 * (f.size - self.size)

        look = (*f.turn, f.tilt)
        self.rest = self.rest or list(look)
        turn, nod, tilt = (v - r for v, r in zip(look, self.rest))
        self.n += 1
        a = max(1 / self.n, dt / c["rest_s"])            # quick at first, then slow
        for i, v in enumerate((turn, nod, 0.0 if self.rolling else tilt)):
            self.rest[i] += a * max(-20.0, min(20.0, v))

        # Tilting swings the nose around the neck. That part is not pointing, so take it out.
        r, neck = math.radians(tilt), c["neck"] * self.size
        nx, ny = f.pts[:5].mean(0)
        want = self.screen[0] / (c["travel"] * self.size)
        if self.scale is None or not 0.8 < self.scale / want < 1.25:
            self.scale = want
            self.anchor = None
            with self.out.lock:
                self.p.lift()
        k = self.scale
        x, y = (size[0] - nx + neck * math.sin(r)) * k, (ny - neck * (1 - math.cos(r))) * k      # mirrored
        per = self.screen[0] / c["travel"]
        home = self.screen[0] / 2 - turn * TURN * per, self.screen[1] / 2 + nod * NOD * per       # where the face points

        why = ("Asleep, say wake up" if self.asleep() else "You have the mouse" if now - self.touched() < c["yield_s"]
               else IDLE if max(abs(turn), abs(nod)) > c["away"] else "")
        was = self.parked
        if self.anchor is None:
            self.anchor = (x, y)
        if why:
            self._let_go()
            self.anchor, self.label = (x, y), why
        elif math.dist((x, y), self.anchor) > c["wake"] * self.size * k:
            self.anchor, self.moved_at = (x, y), now
            if was:                                      # the real mouse may have moved the cursor: start where you look
                with self.out.lock:
                    self.p.c = [min(s - 1.0, max(0.0, h)) for s, h in zip(self.screen, home)]
                    self.p.lift()
                self.level_t = t
                self.label = "Move"
        elif was:                                        # sitting still: let slow drift pass
            self.anchor = tuple(p + dt / 2 * (q - p) for p, q in zip(self.anchor, (x, y)))
        parked = self.parked
        if parked and not was and not why:
            self._let_go()
        self.lips.append((t, f.mouth))
        near = [m for at, m in self.lips if t - at < 0.14]
        if max(near) - min(near) < c["lips_still"]:
            self.still_t = t
        if parked:
            self.open_t = t if f.mouth > c["mouth_shut"] else None
            self.void = True
            self.label = why or "Resting, move your head"
            return

        hold = self._mouth(f.mouth, (x, y), t, now)
        hold |= self._tilt(tilt, t)
        with self.out.lock:
            self.out.active = True
            self.p.feed(x, y, t, float(hold), home)

    # ---- the mouth is the button -----------------------------------
    def _mouth(self, m, pos, t, now):
        """Returns True while the cursor must stand still. The jaw takes the head with it by about 2 degrees,
        opening and closing, so what counts is where you aimed while the mouth last kept still."""
        c, busy = self.cfg, t > self.still_t
        aimed = max(self.still_t, t - 0.5)
        if self.open_t is None:
            if m > c["mouth_open"] and not self.rolling:
                self.open_t, self.void, self.base = t, self.talking(), None
                self.spot = self.out.where(aimed)
                self.label = "Open"
            return busy or m > c["mouth_shut"]
        d = t - self.open_t
        self.void = self.void or self.talking()                  # talking opens the mouth too
        if m < c["mouth_shut"]:
            self.open_t = None
            if self.button is not None:
                self._release(aimed)
            elif self.void or d > c["yawn_s"]:
                self.label = "You were talking" if self.void else "Move"
            elif d > 0.05:
                self._click(D.RIGHT if d > c["right_s"] else D.LEFT, now)
            return True
        if self.button is not None:
            return busy                                          # dragging: the cursor follows
        if not self.void and d < c["yawn_s"]:
            if self.base is None and d > c["settle"]:
                self.base = pos                                  # the head nods a little when the jaw drops: start after that
            if self.base and math.dist(pos, self.base) > c["drag"] * self.size * self.scale:
                with self.out.lock:
                    self._place(self.spot)
                    self.dev.button(D.LEFT, True)
                self.button = D.LEFT
                self._event("Drag")
            elif d > c["right_s"]:
                self.label = "Close for right click"
        elif d >= c["yawn_s"]:
            self.label = "Move"
        return True

    def _release(self, aimed):
        with self.out.lock:
            self._place(self.out.where(aimed))
            self.dev.button(self.button, False)
        self.button = None
        self._event("Drop")

    def _click(self, b, now):
        """A second tap soon after the first is a double click. Desktops want both within 0.4 s, which is
        fast for a jaw, so a slower second tap sends both clicks itself."""
        gap = now - self.tap_t
        again = b == D.LEFT and gap < self.cfg["double_s"] and math.dist(self.spot, self.tap_at) < 80
        at = self.tap_at if again else self.spot
        with self.out.lock:
            self._place(at)
            for _ in range(2 if again and gap > 0.38 else 1):
                self.dev.button(b, True)
                self.dev.button(b, False)
        self.tap_t, self.tap_at = (-9.0 if again else now), at
        self._event("Double click" if again else "Click" if b == D.LEFT else "Right click")

    # ---- tilt to scroll --------------------------------------------
    def _tilt(self, tilt, t):
        """Right ear down scrolls down, left ear down scrolls up, further is faster. Only a quick tilt
        starts it, so leaning your head on your hand does not."""
        c, a = self.cfg, abs(tilt)
        if a < c["level"]:
            self.level_t = t
        if self.rolling:
            on = a > c["tilt_off"]
        else:
            quick = self.tilted or t - self.level_t < c["tilt_s"]
            self.tilted = self.tilted + 1 if a > c["tilt"] and quick and self.open_t is None and not self.talking() else 0
            on = self.tilted > 1
        with self.out.lock:
            if on:
                if not self.rolling:
                    self._place(self.out.where(self.level_t))    # the page you were pointing at
                    self._event("Scroll down" if tilt < 0 else "Scroll up")
                self.out.coast = False
                self.out.scroll_v = [math.copysign(c["tilt_gain"] * (a - c["tilt_off"]), tilt), 0.0]
            elif self.rolling:
                self.out.halt()
                self.p.lift()
                self.label = "Move"
        self.rolling = on
        return a > c["tilt_off"]
