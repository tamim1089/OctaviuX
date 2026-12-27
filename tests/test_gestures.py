"""Plays scripted hands through the gesture engine and checks what the mouse would do.
Shapes are landmark points measured from Google's test photos. Run: .venv/bin/python tests/test_gestures.py"""
import sys
import tomllib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from octaviux import device as D
from octaviux.gestures import Gestures
from octaviux.pointer import Output, Pointer
from octaviux.tracker import Hand

Z = np.load(ROOT / "tests/shapes.npz")
FRAME, PALM = 0.032, 150.0


def fold(*fingers):
    """An open hand with some fingers curled down to the palm."""
    w, p = Z["open_w"].copy(), Z["open_p"].copy()
    for t in fingers:
        w[t], p[t] = w[0] + 0.9 * (w[t - 3] - w[0]), p[0] + 0.9 * (p[t - 3] - p[0])
    return w, p


S = {0: (Z["fist_w"], Z["fist_p"]), 1: (Z["point_w"], Z["point_p"]), 2: (Z["two_w"], Z["two_p"]),
     3: fold(20), 4: (Z["open_w"], Z["open_p"])}
e = D.e


class Fake:
    def __init__(self):
        self.log, self.pos, self.down, self.wheel_y, self.wheel_x = [], None, set(), 0, 0

    def move(self, x, y): self.pos = (x, y)
    def button(self, b, p): self.log.append((b, p)); (self.down.add if p else self.down.discard)(b)
    def wheel(self, dy, dx=0): self.wheel_y += dy; self.wheel_x += dx
    def key(self, c, p): self.log.append(("key", c, p))
    def combo(self, *c): self.log.append(("combo",) + c)


class Rig:
    def __init__(self, noise=0.007, seed=0):
        cfg = tomllib.loads((ROOT / "config.toml").read_text())
        self.dev, self.rng, self.noise = Fake(), np.random.default_rng(seed), noise
        self.ptr = Pointer(cfg["pointer"], (1920, 1080))
        self.out = Output(self.ptr, self.dev, cfg["pointer"] | cfg["gesture"])
        self.g = Gestures(cfg["gesture"] | {"travel": cfg["pointer"]["travel"]}, self.ptr, self.out, self.dev, (1920, 1080))
        self.t, self.at, self.size, self.closed = 100.0, np.array([640.0, 360.0]), PALM, 0.0

    def show(self, fingers, seconds, to=None, pinch=None, size=None):
        """Raise some fingers for a while, moving to a new place. pinch=True taps the thumb,
        fingers=None hides the hand, size pushes the hand nearer or further."""
        n = max(1, round(seconds / FRAME))
        a, b = self.at.copy(), self.at if to is None else np.array(to, float)
        s0, s1 = self.size, size or self.size
        for i in range(n):
            u = (i + 1) / n
            u = 10 * u**3 - 15 * u**4 + 6 * u**5
            self.at, self.size = a + (b - a) * u, s0 + (s1 - s0) * u
            self.closed = min(1.0, self.closed + 0.34) if pinch else max(0.0, self.closed - 0.34)
            if fingers is None:
                self.g.lost(self.t + 0.04)
            else:
                w, p = (v.copy() for v in S[fingers])
                if self.closed and 0 < fingers < 4:                # fingertips travel to the thumb
                    for t in (8, 12, 16)[:fingers]:
                        w[t] += self.closed * 0.95 * (w[4] - w[t])
                        p[t] += self.closed * 0.95 * (p[4] - p[t])
                L = np.linalg.norm(w[0] - w[9])
                w += self.rng.normal(0, self.noise * L, w.shape)
                p = p * self.size + self.at + self.rng.normal(0, self.noise * self.size, p.shape)
                self.frame(w, p)
            self.tick()
        return self

    def frame(self, w, p): self.g.frame(Hand(p, w, 1.0, True, None), (1280, 720), self.t, self.t + 0.04)

    def tick(self):
        for j in range(4):
            self.out.step(self.t + 0.04 + j * 0.008, 0.008)
        self.t += FRAME

    def clicks(self, b): return sum(1 for x in self.dev.log if x == (b, True))
    def moved(self, a): return float(np.hypot(*np.subtract(self.dev.pos, a)))


class Two(Rig):
    """The first hand on one side and a second one on the other."""
    def both(self, a, b, seconds, to=None, to2=None, pinch=False, pinch2=False):
        n = max(1, round(seconds / FRAME))
        s1, s2 = self.at.copy(), getattr(self, "at2", np.array([1000.0, 360.0]))
        for i in range(n):
            u = (i + 1) / n
            u = 10 * u**3 - 15 * u**4 + 6 * u**5
            self.at = s1 + (np.array(to or s1, float) - s1) * u
            self.at2 = s2 + (np.array(to2 or s2, float) - s2) * u
            self.closed = min(1.0, self.closed + 0.34) if pinch else max(0.0, self.closed - 0.34)
            self.closed2 = min(1.0, getattr(self, "closed2", 0) + 0.34) if pinch2 else max(0.0, getattr(self, "closed2", 0) - 0.34)
            h1, h2 = self.hand(a, self.at, self.closed), self.hand(b, self.at2, self.closed2)
            self.g.second(h2, (1280, 720), self.t, self.t + 0.04)
            self.g.frame(h1, (1280, 720), self.t, self.t + 0.04)
            self.tick()
        return self

    def hand(self, fingers, at, closed):
        w, p = (v.copy() for v in S[fingers])
        if closed and 0 < fingers < 4:
            for t in (8, 12, 16)[:fingers]:
                w[t] += closed * 0.95 * (w[4] - w[t])
                p[t] += closed * 0.95 * (p[4] - p[t])
        w += self.rng.normal(0, self.noise * np.linalg.norm(w[0] - w[9]), w.shape)
        return Hand(p * PALM + at + self.rng.normal(0, self.noise * PALM, p.shape), w, 1.0, True, None)

    def keys(self): return [x[1:] for x in self.dev.log if x[0] == "combo"]


def two(b=0, **k): return Two(**k).both(1, b, 0.4)


def start(**k): return Rig(**k).show(1, 0.3)

# --- everyday use

def test_one_finger_moves_the_cursor():
    r = start(); a = r.dev.pos
    r.show(1, 0.4, to=(540, 330)).show(1, 0.2)
    assert r.dev.pos[0] - a[0] > 300 and a[1] - r.dev.pos[1] > 60, (a, r.dev.pos)

def test_left_right_middle_click():
    r = start()
    for n in (1, 2, 3):
        r.show(n, 0.3).show(n, 0.2, pinch=True).show(n, 0.3)
    assert [r.clicks(b) for b in (D.LEFT, D.RIGHT, D.MIDDLE)] == [1, 1, 1] and not r.dev.down, r.dev.log

def test_double_and_triple_click():
    for n in (2, 3):
        r = start()
        for _ in range(n):
            r.show(1, 0.13, pinch=True).show(1, 0.13)
        assert r.clicks(D.LEFT) == n, (n, r.dev.log)

def test_double_click_lands_on_one_spot():
    r = start(noise=0.02)
    spots = []
    press = r.dev.button
    r.dev.button = lambda b, p: (spots.append(r.dev.pos) if p else None, press(b, p))
    for _ in range(2):
        r.show(1, 0.17, pinch=True).show(1, 0.17)
    assert len(spots) == 2 and np.hypot(*np.subtract(*spots)) < 5, spots


def test_click_lands_where_aimed():
    worst = 0
    for seed in range(20):
        r = start(seed=seed).show(1, 0.5, to=(560, 330)).show(1, 0.4)
        a = r.dev.pos
        r.show(1, 0.16, pinch=True)
        worst = max(worst, r.moved(a))
        assert r.clicks(D.LEFT) == 1, seed
    assert worst < 12, worst

def test_drag_then_drop():
    r = start().show(1, 0.2, pinch=True); a = r.dev.pos
    r.show(1, 0.6, to=(520, 360), pinch=True)
    assert D.LEFT in r.dev.down and r.dev.pos[0] - a[0] > 300, (a, r.dev.pos)
    r.show(1, 0.2)
    assert not r.dev.down and r.clicks(D.LEFT) == 1

def test_two_fingers_scroll_both_ways_and_sideways():
    for to, axis, sign in (((640, 250), "y", -1), ((640, 470), "y", 1), ((500, 360), "x", -1), ((780, 360), "x", 1)):
        r = start().show(2, 0.25).show(2, 0.35, to=to)
        v, other = (r.dev.wheel_y, r.dev.wheel_x) if axis == "y" else (r.dev.wheel_x, r.dev.wheel_y)
        assert v * sign > 240 and abs(other) < 0.2 * abs(v), (to, r.dev.wheel_x, r.dev.wheel_y)

def test_bringing_the_hand_back_does_not_scroll_back():
    r = start().show(2, 0.25).show(2, 0.35, to=(640, 250)); down = r.dev.wheel_y
    r.show(2, 0.35, to=(640, 360)); back = r.dev.wheel_y
    assert down < -240 and back <= down, (down, back)
    r.show(2, 0.35, to=(640, 250)); again = r.dev.wheel_y
    assert again < back - 240, (back, again)
    r.show(2, 0.35, to=(640, 360)).show(2, 0.6); again = r.dev.wheel_y
    r.show(2, 0.35, to=(640, 470))
    assert r.dev.wheel_y > again + 240, (again, r.dev.wheel_y)

def test_holding_two_fingers_out_keeps_scrolling():
    r = start().show(2, 0.3).show(2, 0.3, to=(640, 310)).show(2, 0.5); a = r.dev.wheel_y
    r.show(2, 1.0); b = r.dev.wheel_y
    assert b < a - 600, (a, b)                              # 3 cm of hand, and the page keeps going
    r.show(2, 0.2, to=(640, 335)).show(2, 0.3); c = r.dev.wheel_y
    r.show(2, 1.0)
    assert r.dev.wheel_y == c, (c, r.dev.wheel_y)           # 1.5 cm back stops it

def test_a_hand_that_comes_or_goes_is_not_a_swipe():
    for seed in range(8):
        r = Rig(noise=0.012, seed=seed); r.at = np.array([640.0, 900.0])
        r.show(3, 0.4 + 0.07 * seed, to=(640, 330)).show(3, 0.4)
        r.show(3, 0.4 + 0.07 * seed, to=(640, 900)).show(None, 0.4)
        assert r.dev.log == [], (seed, r.dev.log)

def test_three_finger_flicks():
    for to, want in (((500, 360), (e.KEY_LEFTMETA, e.KEY_PAGEUP)), ((780, 360), (e.KEY_LEFTMETA, e.KEY_PAGEDOWN)),
                     ((640, 230), (e.KEY_LEFTMETA,)), ((640, 490), (e.KEY_LEFTMETA, e.KEY_D))):
        r = start().show(3, 0.25).show(3, 0.25, to=to).show(1, 0.3)
        assert r.dev.log == [("combo",) + want], (to, r.dev.log)

def test_open_hand_push_zooms_in():
    r = start().show(4, 0.4).show(4, 0.6, size=PALM * 1.6).show(1, 0.3)
    assert r.dev.log == [("key", e.KEY_LEFTCTRL, True), ("key", e.KEY_LEFTCTRL, False)] and r.dev.wheel_y >= 240, (r.dev.log, r.dev.wheel_y)

# --- things that must NOT happen

def test_a_minute_of_moving_never_clicks():
    r = start(noise=0.012)
    for i in range(60):
        r.show(1, 1.0, to=(500 + 280 * (i % 2), 300 + 20 * (i % 5)))
    assert r.dev.log == [] and r.dev.wheel_y == 0, r.dev.log[:5]

def test_a_minute_of_talking_with_an_open_hand_does_nothing():
    r = Rig(noise=0.012)
    for i in range(80):
        r.show(4, 0.75, to=(420 + 400 * r.rng.random(), 250 + 200 * r.rng.random()), size=PALM * r.rng.uniform(0.95, 1.05))
    assert r.dev.log == [] and r.dev.pos is None and r.dev.wheel_y == 0, (r.dev.log[:5], r.dev.wheel_y)

def test_changing_fingers_moves_and_scrolls_nothing():
    r = start().show(1, 0.3); a = r.dev.pos
    for n in (2, 1, 3, 1, 4, 1, 0, 1):
        r.show(n, 0.25)
    assert r.moved(a) < 15 and r.dev.log == [] and abs(r.dev.wheel_y) < 30, (r.moved(a), r.dev.log, r.dev.wheel_y)

def test_folding_fingers_one_by_one_while_moving():
    r = Rig().show(4, 0.2)
    for i, n in enumerate((3, 2, 1, 0)):
        r.show(n, 0.064, to=(640 - 12 * i, 360))
    assert r.dev.log == [] and abs(r.dev.wheel_y) < 60, (r.dev.log, r.dev.wheel_y)

def test_fist_never_clicks():
    r = start()
    for _ in range(10):
        r.show(0, 0.3).show(1, 0.3)
    assert r.dev.log == [], r.dev.log

def test_the_way_back_from_a_flick_does_not_fire():
    r = start().show(3, 0.25).show(3, 0.25, to=(500, 360)).show(3, 0.4, to=(640, 360))
    assert len(r.dev.log) == 1, r.dev.log

def test_slow_three_finger_drift_does_nothing():
    r = start().show(3, 0.25).show(3, 2.5, to=(440, 360))
    assert r.dev.log == [], r.dev.log

def test_still_two_fingers_do_not_scroll():
    r = start(noise=0.012).show(2, 4)
    assert r.dev.wheel_y == 0 and r.dev.wheel_x == 0, r.dev.wheel_y

# --- camera and tracking trouble

def test_short_dropout_keeps_the_drag_and_long_one_lets_go():
    r = start().show(1, 0.2, pinch=True).show(1, 0.3, to=(560, 360), pinch=True)
    r.show(None, 0.1)
    assert D.LEFT in r.dev.down
    r.show(1, 0.2, pinch=True)
    assert r.clicks(D.LEFT) == 1
    r.show(None, 0.5)
    assert not r.dev.down

def test_hand_returns_elsewhere_without_a_jump():
    r = start().show(1, 0.4, to=(560, 330)); a = r.dev.pos
    r.show(None, 0.8); r.at = np.array([900.0, 450.0]); r.show(1, 0.4)
    assert r.moved(a) < 15, r.moved(a)

def test_one_glitched_frame_does_not_click():
    r = start()
    for _ in range(20):
        w, p = (v.copy() for v in S[1]); w[8] = w[4] + np.array([0.022, 0, 0])
        r.frame(w, p * PALM + r.at); r.tick(); r.show(1, 0.3)
    assert r.dev.log == [], r.dev.log

def test_glitch_during_a_fast_move_does_not_click():
    r = start()
    for i in range(12):
        r.at = r.at + np.array([60.0 * (1 if i < 6 else -1), 0]); w, p = (v.copy() for v in S[1])
        if i in (3, 9): w[8] = w[4]
        r.frame(w, p * PALM + r.at); r.tick()
    assert r.dev.log == [], r.dev.log

def test_hand_outside_the_picture_is_ignored():
    r = start(); a = r.dev.pos
    r.at = np.array([-40.0, 360.0]); r.show(1, 0.6)
    assert r.moved(a) < 3

def test_far_hand_is_ignored():
    r = Rig(); r.size = 40.0; r.show(1, 1).show(1, 0.2, pinch=True)
    assert r.dev.pos is None and r.dev.log == []

def test_near_and_far_hands_feel_the_same():
    d = []
    for size in (90.0, 150.0, 260.0):
        r = Rig(); r.size = size; r.show(1, 0.3); a = r.dev.pos
        r.show(1, 0.4, to=(640 - 0.6 * size, 360)).show(1, 0.2); d.append(r.moved(a))
    assert max(d) / min(d) < 1.15, d

# --- the second hand

def test_second_hand_clicks_where_the_first_points():
    for n, b in ((1, D.LEFT), (2, D.RIGHT), (3, D.MIDDLE)):
        r = two(n)
        at = r.dev.pos
        r.both(1, n, 0.2, pinch2=True).both(1, n, 0.3)
        assert r.clicks(b) == 1 and not r.dev.down, (n, r.dev.log)
        assert r.moved(at) < 12, r.moved(at)


def test_second_hand_drags_while_the_first_moves():
    r = two(1)
    r.both(1, 1, 0.2, pinch2=True)
    assert D.LEFT in r.dev.down
    at = r.dev.pos
    r.both(1, 1, 0.6, to=[500, 360], pinch2=True)
    assert D.LEFT in r.dev.down and r.moved(at) > 200
    r.both(1, 1, 0.3)
    assert not r.dev.down


def test_second_hand_adds_ctrl_shift_super():
    for n, k in ((1, e.KEY_LEFTCTRL), (2, e.KEY_LEFTSHIFT), (3, e.KEY_LEFTMETA)):
        r = two(n)
        r.both(1, n, 0.2, pinch=True).both(1, n, 0.3)
        want = [("key", k, True), (D.LEFT, True), (D.LEFT, False), ("key", k, False)]
        assert r.dev.log == want, (n, r.dev.log)


def test_second_hand_strokes():
    for n, to, k in ((1, [860, 360], (e.KEY_LEFTCTRL, e.KEY_PAGEUP)), (1, [1140, 360], (e.KEY_LEFTCTRL, e.KEY_PAGEDOWN)),
                     (2, [1000, 220], (e.KEY_LEFTCTRL, e.KEY_C)), (2, [1000, 500], (e.KEY_LEFTCTRL, e.KEY_V)),
                     (1, [1000, 220], (e.KEY_VOLUMEUP,)), (3, [1000, 220], (e.KEY_LEFTMETA, e.KEY_UP))):
        r = two(n)
        r.both(1, n, 0.15, to2=to).both(1, n, 0.2).both(1, n, 0.3, to2=[1000, 360]).both(1, n, 0.3)
        # The picture is mirrored: a smaller x in the picture is your right.
        if to[1] == 360:
            k = (e.KEY_LEFTCTRL, e.KEY_PAGEDOWN) if to[0] < 1000 else (e.KEY_LEFTCTRL, e.KEY_PAGEUP)
        assert r.keys() == [k], (n, to, r.dev.log)


def test_two_fingers_on_both_hands_zoom():
    r = Two().both(2, 2, 0.4)
    r.both(2, 2, 0.8, to=[420, 360], to2=[1180, 360])
    grown = r.dev.wheel_y
    assert grown >= 240 and ("key", e.KEY_LEFTCTRL, True) in r.dev.log, (grown, r.dev.log)
    r.both(2, 2, 0.8, to=[640, 360], to2=[960, 360]).both(4, 4, 0.3)
    assert r.dev.wheel_y < grown - 200 and r.dev.log[-1] == ("key", e.KEY_LEFTCTRL, False), r.dev.log


def test_a_minute_of_talking_with_both_hands_does_nothing():
    r = Two(noise=0.012).both(4, 4, 0.4)
    for i in range(60):
        r.both(4, 4 if i % 3 else 0, 1.0, to=list(r.rng.uniform([200, 200], [600, 500])), to2=list(r.rng.uniform([750, 200], [1100, 500])))
    assert not r.dev.log and not r.dev.wheel_y, r.dev.log[:6]


def test_voice_click_lands_where_the_hand_pointed_when_it_was_said():
    r = start()
    said, at = r.t, r.dev.pos                               # "click" is spoken here
    r.show(1, 0.5, to=[500, 300])                           # and the hand has moved on when it is understood
    assert r.moved(at) > 100
    assert np.hypot(*np.subtract(r.out.where(said + 0.03), at)) < 15


def test_resting_hand_is_read_less_often():
    for start in (0, 4):                                    # a fist and an open hand control nothing
        r = Rig()
        r.show(start, 0.6)
        assert r.g.resting() == 3
        r.show(1, FRAME)                                    # the first picture of a raised finger
        assert r.g.resting() == 1
        r.show(1, 0.5)
        assert r.g.count == 1 and r.g.resting() == 1
    r = Rig()
    r.show(0, 0.5)
    r.show(0, 0.12, to=[1000, 360])                         # a fist that moves fast is followed closely
    assert r.g.resting() == 1


def test_second_hand_leaving_lets_go():
    r = two(1)
    r.both(1, 1, 0.2, pinch2=True)
    for _ in range(20):
        r.g.second(None, (1280, 720), r.t, r.t + 0.04)
        r.g.frame(r.hand(1, r.at, 0), (1280, 720), r.t, r.t + 0.04)
        r.tick()
    assert not r.dev.down



if __name__ == "__main__":
    bad = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f(); print("pass ", k[5:].replace("_", " "))
            except AssertionError as x:
                bad += 1; print("FAIL ", k[5:].replace("_", " "), "->", x)
    sys.exit(bad)
