"""Camera set up for hands: full frame rate first, then light, then detail."""
import fcntl
import os
import struct
import time

import cv2

G_CTRL, S_CTRL, QUERY = 0xC008561B, 0xC008561C, 0xC0445624
CTRL = {"dynamic_fps": 0x009A0903, "gain": 0x00980913, "gamma": 0x00980910, "auto_exposure": 0x009A0901,
        "sharpness": 0x0098091B}


class Camera:
    def __init__(self, cfg):
        dev = self._find(cfg["device"])
        self.fd = os.open(f"/dev/video{dev}", os.O_RDWR)
        self.saved = {k: v for k in CTRL if (v := self._get(k)) is not None}
        # In dim light this camera drops to 9 fps unless this is off (measured: 9 -> 31 fps).
        self._set("dynamic_fps", 0)
        self._set("auto_exposure", 3)
        self._set("sharpness", 0)              # sharpening amplifies noise
        self.steps = self._steps()
        self.step = 1                          # the camera's own settings
        for k, v in self.steps[1].items():
            self._set(k, v)
        c = self.cap = cv2.VideoCapture(dev, cv2.CAP_V4L2)
        c.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        c.set(cv2.CAP_PROP_FRAME_WIDTH, cfg["width"])
        c.set(cv2.CAP_PROP_FRAME_HEIGHT, cfg["height"])
        c.set(cv2.CAP_PROP_FPS, 30)
        c.set(cv2.CAP_PROP_CONVERT_RGB, 0)     # keep the JPEG, decode at the size we need
        if not c.isOpened():
            raise SystemExit("Camera is busy or missing. Close other apps that use it.")
        self.w = int(c.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.h = int(c.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.next_light = 0.0
        self.small, self.mean = None, 128.0

    @staticmethod
    def _find(dev):
        """The chosen camera, or the first one that gives pictures when it is not there."""
        for n in [dev] + [n for n in range(10) if n != dev]:
            try:
                fd = os.open(f"/dev/video{n}", os.O_RDWR)
                caps = struct.unpack("16s32s32sIII3I", fcntl.ioctl(fd, 0x80685600, bytes(104)))[5]
                os.close(fd)
                if caps & 1:
                    return n
            except OSError:
                continue
        raise SystemExit("No camera found.")

    def _get(self, name):
        try:
            return struct.unpack("Ii", fcntl.ioctl(self.fd, G_CTRL, struct.pack("Ii", CTRL[name], 0)))[1]
        except OSError:
            return None

    def _set(self, name, value):
        try:
            fcntl.ioctl(self.fd, S_CTRL, struct.pack("Ii", CTRL[name], value))
        except OSError:
            pass                               # this camera lacks the control

    def _range(self, name):
        """(lowest, highest, default) of a control, or None when this camera lacks it."""
        try:
            r = struct.unpack("II32siiiiI2I", fcntl.ioctl(self.fd, QUERY, struct.pack("II32siiiiI2I", CTRL[name], 0, b"", 0, 0, 0, 0, 0, 0, 0)))
            return r[3], r[4], r[6]
        except OSError:
            return None

    def _steps(self):
        """Camera settings from darkest to brightest. Read from the camera, so it works on others too."""
        gain, gamma = self._range("gain"), self._range("gamma")
        out = []
        for f in (-0.5, 0, 0.25, 0.5, 0.75, 1):
            s = {}
            if gain:
                lo, hi, d = gain
                s["gain"] = round(d + max(0, f) * (hi - d))
            if gamma:
                lo, hi, d = gamma
                s["gamma"] = round(min(hi, d + f * d) if f >= 0 else max(lo, d + f * d))
            out.append(s)
        return out

    def light(self, mean, now, hand=None):
        """Keep the hand at a good brightness, or the whole picture while there is no hand. The screen
        lights the hand far more than the room, so the picture's average alone leaves it white.
        One step changes the brightness about 1.5x and the band is 2.6x wide, so it never flips back and forth."""
        if now < self.next_light:
            return
        self.next_light = now + 0.7                # the camera's own exposure needs this long to settle
        see = mean if hand is None else hand
        step = self.step + (see < 70) - (see > 185)
        if step != self.step and 0 <= step < len(self.steps):
            self.step = step
            for k, v in self.steps[step].items():
                self._set(k, v)

    @property
    def dark(self):
        return self.step == len(self.steps) - 1

    def grab(self):
        """Wait for the next frame. False if the camera stopped answering."""
        return self.cap.grab()

    def moved(self):
        """Cheap look at a 160x90 grey picture: did anything move since last time?"""
        ok, buf = self.cap.retrieve()
        if not ok:
            return False
        g = cv2.imdecode(buf.reshape(-1), cv2.IMREAD_REDUCED_GRAYSCALE_8)
        if g is None:
            return False
        self.mean = float(g.mean())
        g = cv2.blur(g, (5, 5))
        old, self.small = self.small, g
        return old is None or int(cv2.countNonZero(cv2.compare(cv2.absdiff(g, old), 8, cv2.CMP_GT))) > 12

    def picture(self, reduce):
        """Decode the grabbed frame at 1/reduce size. Returns (image, scale, capture time in s)."""
        t = self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        ok, buf = self.cap.retrieve()
        if not ok:
            return None
        now = time.monotonic()
        if not 0 <= now - t < 0.5:
            t = now - 0.03
        flag = {1: cv2.IMREAD_COLOR, 2: cv2.IMREAD_REDUCED_COLOR_2, 4: cv2.IMREAD_REDUCED_COLOR_4}[reduce]
        img = cv2.imdecode(buf.reshape(-1), flag)
        if img is None:
            return None                        # a damaged frame, skip it
        self.mean = float(img[::16, ::16].mean())
        return img, float(reduce), t

    def close(self):
        self.cap.release()
        for k, v in self.saved.items():
            self._set(k, v)
        os.close(self.fd)
