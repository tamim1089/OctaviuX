"""Plays scripted heads through the head engine and checks what the mouse would do.
The noise is what the face model showed on a still photo with a weak camera's grain: 0.2 px on the nose,
0.13 degrees on the angle, 0.0025 on the mouth. Run: .venv/bin/python tests/test_head.py"""
import math
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from test_gestures import FRAME, Fake
from octaviux import device as D
from octaviux.head import NOD, TURN, Head
from octaviux.pointer import Output, Pointer

SHUT, OPEN = 0.08, 0.36


class Rig:
    def __init__(self, seed=0, noise=1.0):
        cfg = tomllib.loads((ROOT / "config.toml").read_text())
        self.dev, self.rng, self.noise = Fake(), np.random.default_rng(seed), noise
        self.ptr = Pointer(cfg["pointer"], (1920, 1080))
        self.out = Output(self.ptr, self.dev, cfg["pointer"] | cfg["gesture"])
        self.g = Head(cfg["head"], self.ptr, self.out, self.dev, (1920, 1080))
        self.t, self.now = 100.0, dict(right=0.0, down=0.0, tilt=0.0, mouth=SHUT, size=160.0, sit=0.0)

    def go(self, seconds, **to):
        """right, down: degrees the head turns to your right and down. tilt: right ear down.
        sit: how far you slide sideways, in eye widths. All moves are smooth."""
        n = max(1, round(seconds / FRAME))
        a = dict(self.now)
        for i in range(n):
            u = (i + 1) / n
            u = 10 * u**3 - 15 * u**4 + 6 * u**5
            self.now = {k: a[k] + (to.get(k, a[k]) - a[k]) * u for k in a}
            self.frame()
        return self

    def frame(self):
        s, r = SimpleNamespace(**self.now), lambda sd: self.rng.normal(0, sd * self.noise)
        down = s.down + 2.4 * min(1.0, max(0.0, s.mouth - SHUT) / 0.2)          # the jaw takes the head with it
        neck = 0.6 * s.size
        x = 640 - s.size * (TURN * s.right + s.sit) - neck * math.sin(math.radians(s.tilt)) + r(0.2)
        y = 360 + s.size * NOD * down + r(0.15)
        f = SimpleNamespace(pts=np.tile([x, y], (5, 1)), size=s.size * (1 + r(0.002)), mouth=s.mouth + r(0.0025),
                            turn=(-s.right + r(0.13), down + r(0.13)), tilt=-s.tilt + r(0.05))
        self.g.frame(f, (1280, 720), self.t, self.t + 0.04)
        self.tick()

    def gone(self, seconds):
        for _ in range(round(seconds / FRAME)):
            self.g.lost(self.t + 0.04)
            self.tick()
        return self

    def tick(self):
        for j in range(4):
            self.out.step(self.t + 0.04 + j * 0.008, 0.008)
        self.t += FRAME

    def wake(self):
        """Look around once, so the head has the cursor, and rest in the middle."""
        return self.go(0.4).go(0.4, right=4).go(0.4, right=0).go(0.5)

    def tap(self, hold=0.12):
        return self.go(0.13, mouth=OPEN).go(hold).go(0.13, mouth=SHUT).go(0.1)

    def clicks(self, b=D.LEFT): return sum(1 for x in self.dev.log if x == (b, True))
    def moved(self, a): return math.dist(self.dev.pos, a)


def test_turning_moves():
    r = Rig().wake()
    a = r.dev.pos
    r.go(0.4, right=6).go(0.3)
    assert 400 < r.dev.pos[0] - a[0] < 750 and abs(r.dev.pos[1] - a[1]) < 40, (a, r.dev.pos)
    b = r.dev.pos
    r.go(0.4, down=4).go(0.3)
    assert 150 < r.dev.pos[1] - b[1] < 450, (b, r.dev.pos)


def test_every_corner_within_12_degrees():
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        r = Rig().wake().go(0.5, right=12 * sx, down=9 * sy).go(0.3)
        x, y = r.dev.pos
        assert (x > 1880 if sx > 0 else x < 40) and (y > 1040 if sy > 0 else y < 40), (sx, sy, r.dev.pos)


def test_a_still_head_keeps_the_cursor_still():
    r = Rig().wake().go(0.5, right=3).go(0.5)
    p = []
    for _ in range(90):
        r.frame()
        p.append(r.dev.pos)
    assert np.ptp(p, 0).max() < 8, np.ptp(p, 0)


def test_mouth_clicks_where_you_aimed():
    for seed in range(8):
        r = Rig(seed).wake().go(0.4, right=5, down=2).go(0.4)
        a = r.dev.pos
        r.tap()
        assert r.clicks() == 1 and r.clicks(D.RIGHT) == 0 and not r.dev.down, r.dev.log
        assert r.moved(a) < 12, (a, r.dev.pos)


def test_two_taps_double_click():
    for wait in (0.02, 0.25):                                         # a quick jaw and a slow one
        r = Rig().wake().tap(0.03).go(wait).tap(0.03)
        assert r.clicks() >= 2 and r.g.tap_t < 0 and not r.dev.down, (wait, r.dev.log)


def test_two_slow_taps_are_two_clicks():
    r = Rig().wake().tap().go(1.2).tap()
    assert r.clicks() == 2


def test_hold_is_a_right_click():
    r = Rig().wake().tap(0.8)
    assert r.clicks(D.RIGHT) == 1 and r.clicks() == 0, r.dev.log


def test_a_yawn_does_nothing():
    r = Rig().wake()
    a = r.dev.pos
    r.go(0.6, mouth=0.7).go(2.5).go(0.6, mouth=SHUT).go(0.2)
    assert not r.dev.log and r.moved(a) < 12, r.dev.log


def test_open_and_turn_drags():
    r = Rig().wake().go(0.4, right=-4).go(0.4)
    a = r.dev.pos
    r.go(0.13, mouth=OPEN).go(0.35)
    seen, move = [], r.dev.button
    r.dev.button = lambda b, p: (seen.append((p, r.dev.pos)), move(b, p))
    r.go(0.6, right=5)
    assert r.dev.down == {D.LEFT} and math.dist(seen[0][1], a) < 12, (a, seen)
    r.go(0.3)
    b = r.dev.pos
    r.go(0.13, mouth=SHUT).go(0.2)
    assert not r.dev.down and r.clicks() == 1 and b[0] - a[0] > 400 and r.moved(b) < 45, (a, b, r.dev.pos)


def test_a_smile_or_small_talk_is_no_click():
    r = Rig().wake().go(0.3, mouth=0.18).go(1).go(0.3, mouth=SHUT)
    for _ in range(12):
        r.go(0.1, mouth=0.22).go(0.1, mouth=0.05)
    assert not r.dev.log, r.dev.log


def test_talking_never_clicks():
    r = Rig().wake()
    r.g.talking = lambda: True
    for _ in range(6):
        r.go(0.12, mouth=0.4).go(0.12, mouth=0.05)
    assert not r.dev.log
    r.g.talking = lambda: False
    r.go(0.3).tap()
    assert r.clicks() == 1


def test_tilting_scrolls_and_keeps_the_cursor():
    for tilt, way in ((14, -1), (-14, 1)):
        r = Rig().wake().go(0.4, right=4).go(0.4)
        a = r.dev.pos
        r.go(0.35, tilt=tilt).go(0.6)
        assert r.dev.wheel_y * way > 120 and r.moved(a) < 40, (r.dev.wheel_y, a, r.dev.pos)
        r.go(0.3, tilt=0).go(0.2)
        w = r.dev.wheel_y
        r.go(0.5)
        assert r.dev.wheel_y == w and r.moved(a) < 60 and not r.dev.log, (a, r.dev.pos)


def test_a_little_tilt_does_not_scroll():
    r = Rig().wake().go(0.4, tilt=7).go(1)
    assert r.dev.wheel_y == 0


def test_leaning_on_your_hand_does_not_scroll():
    r = Rig().wake().go(2.5, tilt=18).go(4)
    assert r.dev.wheel_y == 0, r.dev.wheel_y


def test_face_gone_lets_go():
    r = Rig().wake().go(0.13, mouth=OPEN).go(0.3).go(0.4, right=5)
    assert r.dev.down
    r.gone(0.5)
    assert not r.dev.down
    r.now["mouth"] = OPEN                                             # comes back with an open mouth
    r.go(0.3).go(0.2, mouth=SHUT).go(0.3)
    assert r.clicks() == 1


def test_a_short_loss_changes_nothing():
    r = Rig().wake().go(0.4, right=5).go(0.4)
    a = r.dev.pos
    r.gone(0.12).go(0.3)
    assert r.moved(a) < 12


def test_nothing_happens_before_you_move():
    r = Rig().go(1).tap().go(0.5)
    assert not r.dev.log and r.dev.pos is None


def test_eating_after_a_rest_clicks_nothing():
    r = Rig().wake().go(21)
    for _ in range(5):
        r.tap().go(0.3)
    assert not r.dev.log and r.g.label.startswith("Resting"), (r.dev.log, r.g.label)
    r.go(0.4, right=5).go(0.4).tap()
    assert r.clicks() == 1


def test_your_real_mouse_wins():
    r = Rig().wake()
    hand = r.t
    r.g.touched = lambda: hand if r.t - hand > 0.5 else r.t
    a = r.dev.pos
    r.go(0.4, right=6).tap()
    assert r.moved(a) < 1 and not r.dev.log, (a, r.dev.pos)
    r.go(1.5).go(0.4, right=0).go(0.4).tap()
    assert r.clicks() == 1


def test_looking_away_does_nothing():
    r = Rig().wake().go(0.4, right=40).go(0.3)
    r.tap()
    assert not r.dev.log


def test_asleep_does_nothing():
    r = Rig().wake()
    r.g.asleep = lambda: True
    a = r.dev.pos
    r.go(0.4, right=6).tap()
    assert r.moved(a) < 1 and not r.dev.log


def test_leaning_and_sliding_do_not_lose_the_screen():
    r = Rig().wake().go(1, size=210).go(0.5).go(1, sit=0.3).go(0.5)   # closer, then 3 cm to the side
    r.go(0.5, right=13, down=9).go(0.3)
    assert r.dev.pos[0] > 1800 and r.dev.pos[1] > 1000, r.dev.pos
    r.go(0.6, right=-13, down=-9).go(0.3)
    assert r.dev.pos[0] < 120 and r.dev.pos[1] < 80, r.dev.pos


if __name__ == "__main__":
    bad = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and getattr(fn, "__module__", "") == "__main__":
            try:
                fn()
                print("pass ", name[5:].replace("_", " "))
            except AssertionError as x:
                bad += 1
                print("FAIL ", name[5:].replace("_", " "), "", str(x)[:230])
    sys.exit(bool(bad))
