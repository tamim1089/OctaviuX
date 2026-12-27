"""Camera set up for hands: full frame rate first, then light, then detail."""
import fcntl
import os
import struct
import time

import cv2

G_CTRL, S_CTRL = 0xC008561B, 0xC008561C
CTRL = {"dynamic_fps": 0x009A0903, "gain": 0x00980913, "gamma": 0x00980910, "auto_exposure": 0x009A0901,
        "sharpness": 0x0098091B}


class Camera:
    def __init__(self, cfg):
        dev = cfg["device"]
        self.fd = os.open(f"/dev/video{dev}", os.O_RDWR)
        self.saved = {k: v for k in CTRL if (v := self._get(k)) is not None}
        # In dim light this camera drops to 9 fps unless this is off (measured: 9 -> 31 fps).
        self._set("dynamic_fps", 0)
        self._set("auto_exposure", 3)
        self._set("sharpness", 0)              # sharpening amplifies noise
        self.dark = None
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

    def light(self, mean, now):
        """Brighten inside the camera when the room is dark, before the picture is compressed.
        The boost makes this camera about 5x brighter (33 -> 170), so it is only dropped when
        the picture is nearly white. A smaller gap makes it flip back and forth."""
        if now < self.next_light:
            return
        self.next_light = now + 2.0
        if self.dark is not True and mean < 60:
            self.dark = True
            self._set("gain", 4)
            self._set("gamma", 200)
        elif self.dark is not False and mean > 235:
            self.dark = False
            self._set("gain", 0)
            self._set("gamma", 100)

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
