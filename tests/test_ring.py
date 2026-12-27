"""Plays scripted pinches through the ring and checks what the mouse and keyboard would do.
Run: .venv/bin/python tests/test_ring.py"""
import math
import tomllib

from test_gestures import FRAME, PALM, ROOT, Fake, Two, D, Output, Pointer, e, np
from octaviux.ring import CLICKS, PAGE, TABS, WAYS, WINDOW, Ring

M, C = e.KEY_LEFTMETA, e.KEY_LEFTCTRL


class Rig(Two):
    def __init__(self, noise=0.007, seed=0, shape=1):
        cfg = tomllib.loads((ROOT / "config.toml").read_text())
        g = cfg["gesture"] | cfg["ring"]
        self.dev, self.rng, self.noise, self.shape = Fake(), np.random.default_rng(seed), noise, shape
        self.ptr = Pointer(cfg["pointer"], (1920, 1080))
        self.out = Output(self.ptr, self.dev, cfg["pointer"] | g)
        self.g = Ring(g, self.ptr, self.out, self.dev, (1920, 1080))
        self.t, self.at, self.size, self.closed = 100.0, np.array([640.0, 360.0]), PALM, 0.0

    def go(self, seconds, by=(0, 0), pinch=False):
        """by: palm lengths, as you see it: right and down are positive."""
        return self.show(self.shape, seconds, to=self.at + np.array([-by[0], by[1]]) * PALM, pinch=pinch)

    def wake(self): return self.go(0.2).go(0.15, pinch=True).go(0.2)

    def mark(self, way, wait=0.0, far=0.5, then=None):
        """Pinch, wait, pull, let go. then: the way inside the second ring."""
        d = lambda w: (far * math.cos(math.radians(45 * WAYS.index(w))), far * math.sin(math.radians(45 * WAYS.index(w))))
        self.go(0.12 + wait, pinch=True).go(0.2, d(way), pinch=True)
        if then:
            self.go(0.6, pinch=True).go(0.2, d(then), pinch=True)
        return self.go(0.25)


def test_a_passing_hand_moves_nothing():
    r = Rig().go(0.5).go(0.4, (1, 0.5)).go(0.3)
    assert r.dev.pos is None and not r.dev.log


def test_cursor_follows_and_quick_pinch_clicks():
    r = Rig().wake(); r.go(0.1); a = r.dev.pos
    r.go(0.4, (0.5, 0.2)).go(0.2); b = r.dev.pos
    assert b[0] - a[0] > 250 and b[1] > a[1]
    r.go(0.15, pinch=True).go(0.2)
    assert r.clicks(D.LEFT) == 1 and not r.dev.down and math.dist(r.dev.pos, b) < 12, (r.dev.pos, b)


def test_double_click_lands_on_one_spot():
    r = Rig().wake(); r.go(0.12, pinch=True).go(0.12).go(0.12, pinch=True).go(0.2)
    assert r.clicks(D.LEFT) == 2


def test_every_quick_mark_with_shaky_tracking():
    bad = []
    for way, (name, what, _) in PAGE.items():
        for seed in range(12):
            for shape in (1, 2, 3):
                r = Rig(noise=0.015, seed=seed, shape=shape).wake(); r.dev.log.clear(); r.dev.wheel_y = 0
                r.mark(way)
                ok = (r.keys() == [(e.KEY_PAGEUP if way == "up" else e.KEY_PAGEDOWN,)] if what == "roll" else r.dev.down == {D.LEFT} if what == "grab"
                      else r.clicks(D.RIGHT) == 1 if what[0] == D.RIGHT else r.keys() == [what])
                if not ok: bad.append((way, seed, shape, r.dev.log, r.dev.wheel_y))
    assert not bad, (len(bad), bad[:3])


def test_second_ring():
    for first, ring in (("up right", WINDOW), ("down left", TABS)):
        for way, (name, what, _) in ring.items():
            r = Rig().wake(); r.dev.log.clear(); r.mark(first, then=way)
            assert r.keys() == [what], (name, r.dev.log)
    r = Rig().wake(); r.dev.log.clear(); r.mark("down right", then="left")
    assert r.dev.log == [("key", C, True), (D.LEFT, True), (D.LEFT, False), ("key", C, False)]


def test_slow_hand_still_gets_the_first_choice():
    r = Rig().wake(); r.dev.log.clear()
    r.go(0.7, pinch=True).go(0.3, (0.4, -0.4), pinch=True).go(0.9, pinch=True); assert r.g.view[1]["right"] == "Right half"
    r.go(0.3); assert r.keys() == [(M,)], r.dev.log
    r = Rig().wake(); r.dev.log.clear()                      # out into the second ring and back again: nothing
    r.go(0.1, pinch=True).go(0.3, (0.4, -0.4), pinch=True).go(0.7, pinch=True).go(0.2, (0.4, 0), pinch=True).go(0.2, (-0.4, 0), pinch=True).go(0.3)
    assert not r.dev.log, r.dev.log


def test_back_to_the_middle_cancels():
    r = Rig().wake(); r.dev.log.clear()
    r.go(0.12, pinch=True).go(0.2, (0.5, 0), pinch=True).go(0.25, (-0.5, 0), pinch=True).go(0.2)
    assert not r.dev.log, r.dev.log


def test_labels_come_only_when_you_wait():
    r = Rig().wake(); r.go(0.25, pinch=True); assert r.g.view is None
    r.go(0.4, pinch=True); assert len(r.g.view[1]) == 8 and r.g.view[2] is None
    r.go(0.2, (0.5, 0), pinch=True); assert r.g.view[2] == "right"
    r.go(0.2); assert r.g.view is None


def test_scroll_keeps_going_and_stops_at_once():
    r = Rig().wake(); r.go(0.12, pinch=True).go(0.2, (0, 0.4), pinch=True).go(0.2, pinch=True); a = r.dev.wheel_y
    r.go(1.0, pinch=True); b = r.dev.wheel_y
    r.go(0.1); c = r.dev.wheel_y; r.go(0.5)
    assert a - b > 600 and abs(r.dev.wheel_y - c) < 60 and not r.clicks(D.LEFT), (a, b, c, r.dev.wheel_y)


def test_grab_carries_until_the_next_pinch():
    r = Rig().wake(); r.mark("up left"); a = r.dev.pos
    r.go(0.4, (0.5, 0)); assert r.dev.down == {D.LEFT} and r.dev.pos[0] - a[0] > 200
    r.go(0.15, pinch=True).go(0.2)
    assert not r.dev.down and r.clicks(D.LEFT) == 1


def test_lost_hand_lets_go_of_everything():
    r = Rig().wake(); r.mark("up left"); assert r.dev.down
    r.show(None, 0.6); assert not r.dev.down and not r.g.awake
    r = Rig().wake(); r.dev.log.clear(); r.go(0.1, pinch=True).go(0.2, (0.5, 0), pinch=True).show(None, 0.6); assert not r.dev.log


def test_a_fist_and_noise_do_nothing():
    r = Rig(noise=0.02).wake(); r.dev.log.clear(); a = r.dev.pos
    r.show(0, 1.0).go(3.0)
    assert not r.dev.log, r.dev.log


def test_two_hands_zoom_and_the_other_hand_has_the_window_ring():
    r = Rig().wake(); r.both(1, 1, 0.3); r.dev.log.clear()
    r.both(1, 1, 0.2, pinch=True, pinch2=True).both(1, 1, 0.6, to2=(1250, 360), pinch=True, pinch2=True)
    assert r.dev.wheel_y > 200 and ("key", C, True) in r.dev.log
    r.both(1, 1, 0.3); assert ("key", C, False) == r.dev.log[-1] and not r.clicks(D.LEFT)
    r = Rig().wake(); r.both(1, 1, 0.3); r.dev.log.clear(); x, y = getattr(r, "at2")
    r.both(1, 1, 0.15, pinch2=True).both(1, 1, 0.2, to2=(x + 75, y), pinch2=True).both(1, 1, 0.2)
    assert r.keys() == [(M, e.KEY_LEFT)], r.dev.log


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try: f(); print("pass", n)
            except AssertionError as x: print("FAIL", n, str(x)[:300])
