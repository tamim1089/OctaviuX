"""A virtual mouse made through /dev/uinput. GNOME on Wayland treats it as real hardware."""
import time

from evdev import AbsInfo, UInput, ecodes as e

LEFT, RIGHT, MIDDLE = e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE
KEYS = list(range(e.KEY_ESC, e.KEY_KPDOT)) + [
    e.KEY_F11, e.KEY_F12, e.KEY_HOME, e.KEY_END, e.KEY_UP, e.KEY_DOWN, e.KEY_LEFT, e.KEY_RIGHT, e.KEY_PAGEUP, e.KEY_PAGEDOWN,
    e.KEY_DELETE, e.KEY_LEFTMETA, e.KEY_SYSRQ, e.KEY_MUTE, e.KEY_VOLUMEUP, e.KEY_VOLUMEDOWN, e.KEY_PLAYPAUSE, e.KEY_NEXTSONG,
    e.KEY_PREVIOUSSONG, e.KEY_BRIGHTNESSUP, e.KEY_BRIGHTNESSDOWN]
SIGNS = {" ": "SPACE", "'": "APOSTROPHE", ",": "COMMA", ".": "DOT", "-": "MINUS", "/": "SLASH", ";": "SEMICOLON", "=": "EQUAL"}
SHIFTED = {"?": "/", ":": ";", "!": "1", '"': "'", "_": "-", "@": "2", "%": "5", "(": "9", ")": "0"}
N = 65535


class Device:
    def __init__(self, screen):
        self.w, self.h = screen
        ax = AbsInfo(value=0, min=0, max=N, fuzz=0, flat=0, resolution=200)
        self.ptr = UInput({
            e.EV_KEY: [LEFT, RIGHT, MIDDLE],
            e.EV_ABS: [(e.ABS_X, ax), (e.ABS_Y, ax)],
            e.EV_REL: [e.REL_WHEEL, e.REL_HWHEEL, e.REL_WHEEL_HI_RES, e.REL_HWHEEL_HI_RES],
        }, name="OctaviuX pointer", vendor=0x5346, product=1)
        self.kbd = UInput({e.EV_KEY: KEYS}, name="OctaviuX keys", vendor=0x5346, product=2)
        self.down = set()
        self.notch = [0, 0]
        self.last = None
        self.sent = 0.0                        # when our last event went out

    def _syn(self, dev):
        dev.syn()
        self.sent = time.monotonic()

    def move(self, x, y):
        p = (int(x / (self.w - 1) * N), int(y / (self.h - 1) * N))
        if p == self.last:
            return
        self.last = p
        self.ptr.write(e.EV_ABS, e.ABS_X, p[0])
        self.ptr.write(e.EV_ABS, e.ABS_Y, p[1])
        self._syn(self.ptr)

    def button(self, b, pressed):
        if pressed == (b in self.down):
            return
        (self.down.add if pressed else self.down.discard)(b)
        self.ptr.write(e.EV_KEY, b, int(pressed))
        self._syn(self.ptr)

    def wheel(self, dy, dx=0):
        """dy > 0 scrolls up. Units: 120 = one wheel notch."""
        if not (dy or dx):
            return
        for i, (v, hi, lo) in enumerate(((dy, e.REL_WHEEL_HI_RES, e.REL_WHEEL),
                                         (dx, e.REL_HWHEEL_HI_RES, e.REL_HWHEEL))):
            if not v:
                continue
            self.ptr.write(e.EV_REL, hi, v)
            self.notch[i] += v
            n = int(self.notch[i] / 120)
            if n:
                self.notch[i] -= n * 120
                self.ptr.write(e.EV_REL, lo, n)
        self._syn(self.ptr)

    def key(self, code, pressed):
        self.kbd.write(e.EV_KEY, code, int(pressed))
        self._syn(self.kbd)

    def combo(self, *codes):
        for c in codes:
            self.key(c, True)
        for c in reversed(codes):
            self.key(c, False)

    def type(self, text):
        """Types on a US keyboard layout. Signs it does not know are skipped."""
        for c in text:
            up = c.isupper() or c in SHIFTED
            k = getattr(e, "KEY_" + SIGNS.get(SHIFTED.get(c, c), SHIFTED.get(c, c).upper()), None)
            if k:
                self.combo(*([e.KEY_LEFTSHIFT] if up else []), k)
                time.sleep(0.004)              # some apps drop letters that arrive faster

    def release_all(self):
        for b in list(self.down):
            self.button(b, False)
        for c in KEYS:
            self.kbd.write(e.EV_KEY, c, 0)
        self._syn(self.kbd)

    def close(self):
        self.release_all()
        self.ptr.close()
        self.kbd.close()
