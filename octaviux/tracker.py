"""Hand tracking: Google's MediaPipe hand models run directly on OpenVINO.

Pipeline follows Zhang et al. 2020 (MediaPipe Hands, arXiv 2006.10214): a palm
detector finds the hand once, then the landmark model tracks it from crop to crop.
"""
from pathlib import Path

import cv2
import numpy as np
import openvino as ov

MODELS = Path(__file__).resolve().parent.parent / "models"
LANDMARKS = MODELS / "hand_landmarks_int8.xml"      # 8-bit version made by tools/compress.py
PALM, LM = 192, 224
# Landmarks that barely move when fingers bend. MediaPipe builds its crop from these.
STABLE = [0, 1, 2, 3, 5, 6, 9, 10, 13, 14, 17, 18]


def anchors(*grids):
    """Centres of the boxes a MediaPipe detector scores, for (grid size, boxes per cell) pairs."""
    out = []
    for grid, per_cell in grids:
        c = (np.arange(grid) + 0.5) / grid
        xy = np.stack(np.meshgrid(c, c), -1).reshape(-1, 2)
        out.append(np.repeat(xy, per_cell, 0))
    return np.concatenate(out).astype(np.float32)


def same(a, b, near):
    """True when two boxes sit on the same hand."""
    return np.hypot(a[0] - b[0], a[1] - b[1]) < near * max(a[2], b[2])


class Hand:
    __slots__ = ("pts", "world", "score", "right", "roi")

    def __init__(self, pts, world, score, right, roi):
        self.pts, self.world, self.score, self.right, self.roi = pts, world, score, right, roi


class Tracker:
    def __init__(self, threads=1, min_presence=0.5, min_palm=0.5, two=True):
        self.two = two
        core = ov.Core()
        cfg = {"PERFORMANCE_HINT": "LATENCY", "INFERENCE_NUM_THREADS": threads, "NUM_STREAMS": 1}
        self.palm = core.compile_model(str(MODELS / "hand_detector.tflite"), "CPU", cfg).create_infer_request()
        self.lm = core.compile_model(str(LANDMARKS if LANDMARKS.exists() else MODELS / "hand_landmarks_detector.tflite"), "CPU", cfg).create_infer_request()
        self.anchors = anchors((24, 2), (12, 6))
        self.min_presence, self.min_palm = min_presence, min_palm
        self.luts = {}
        self.reset()

    def reset(self):
        self.roi = self.roi2 = None          # (cx, cy, size, angle) in full-image pixels
        self.other, self.n, self.gone = None, 0, 0
        self.crop, self.glow, self.dim, self.miss = None, None, False, 0

    # ---- image quality -------------------------------------------------
    def enhance(self, crop):
        """Light blur, then auto gamma. Best of 12 effects tested in dim light: finger error
        3.1% -> 2.2% of palm length, palms found 19/28 -> 28/28. CLAHE and sharpening found 6/28."""
        m = max(float(crop[::4, ::4].mean()), 2.0) / 255
        g = round(min(4.0, max(1.0, np.log(m) / np.log(110 / 255))), 1)
        if self.dim and m > 0.46:
            g = round(max(0.25, np.log(m) / np.log(110 / 255)), 1)        # washed out by a bright screen: darken
        elif g < 1.15:
            return crop                        # bright enough already
        if g not in self.luts:
            self.luts[g] = (255 * (np.arange(256) / 255) ** (1 / g)).astype(np.uint8)
        return cv2.LUT(cv2.GaussianBlur(crop, (0, 0), 1.0), self.luts[g])

    # ---- palm detector -------------------------------------------------
    def find_palms(self, img, scale, taken=(), most=2):
        """Boxes of up to `most` hands that are not in `taken` yet, best first.
        img is BGR, scale converts img pixels to full-frame pixels."""
        h, w = img.shape[:2]
        s = PALM / max(h, w)
        nh, nw = round(h * s), round(w * s)
        small = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
        small = self.enhance(small)
        top, left = (PALM - nh) // 2, (PALM - nw) // 2
        x = np.zeros((1, PALM, PALM, 3), np.float32)
        x[0, top:top + nh, left:left + nw] = small[..., ::-1] * (1 / 255.0)
        self.palm.infer({0: x}, share_inputs=True)
        raw = self.palm.get_output_tensor(0).data[0]
        score = self.palm.get_output_tensor(1).data[0, :, 0]
        found = []
        for i in np.argsort(-score)[:60]:
            if 1 / (1 + np.exp(-np.clip(score[i], -50, 50))) < self.min_palm or len(found) == most:
                break
            box = raw[i] / PALM
            a = self.anchors[i]
            cx, cy = box[0] + a[0], box[1] + a[1]
            size = max(box[2], box[3])
            wrist = box[4:6] + a
            mid = box[8:10] + a
            ang = np.arctan2(mid[1] - wrist[1], mid[0] - wrist[0]) + np.pi / 2
            # MediaPipe: move the box half a palm toward the fingers, grow it 2.6x.
            cx += 0.5 * size * np.sin(ang)
            cy -= 0.5 * size * np.cos(ang)
            k = PALM / s * scale
            ox, oy = left / PALM, top / PALM
            roi = ((cx - ox) * k, (cy - oy) * k, size * 2.6 * k, float(ang))
            if not any(same(roi, r, 0.3) for r in [*taken, *found]):    # the detector reports each hand many times
                found.append(roi)
        return found

    # ---- landmark model ------------------------------------------------
    @staticmethod
    def cut(img, scale, roi, n):
        """An upright n x n crop of the box, and the matrix from crop pixels to full-frame pixels."""
        cx, cy, size, ang = roi
        c, s = np.cos(ang), np.sin(ang)
        k = size / n
        M = np.array([[c * k, -s * k, cx - (c - s) * size / 2],
                      [s * k, c * k, cy - (s + c) * size / 2]], np.float32)
        return cv2.warpAffine(img, M / scale, (n, n), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                              borderMode=cv2.BORDER_REPLICATE), M

    def _landmarks(self, img, scale, roi):
        c, s = np.cos(roi[3]), np.sin(roi[3])
        crop, M = self.cut(img, scale, roi, LM)
        self.glow = float(crop[56:168:4, 56:168:4].mean())      # how bright the hand is, for the camera
        crop = self.enhance(crop)
        self.crop = crop
        x = crop[None, ..., ::-1].astype(np.float32) * (1 / 255.0)
        self.lm.infer({0: x}, share_inputs=True)
        score = float(self.lm.get_output_tensor(1).data[0, 0])
        if score < self.min_presence:
            return None
        p = self.lm.get_output_tensor(0).data.reshape(21, 3)
        pts = p[:, :2] @ M[:, :2].T + M[:, 2]
        w = self.lm.get_output_tensor(3).data.reshape(21, 3).copy()
        w[:, :2] = w[:, :2] @ np.array([[c, s], [-s, c]], np.float32)
        return Hand(pts, w, score, float(self.lm.get_output_tensor(2).data[0, 0]) > 0.5, roi)

    @staticmethod
    def _roi_from(pts):
        p = pts[STABLE]
        target = 0.25 * (pts[5] + pts[13]) + 0.5 * pts[9]
        d = target - pts[0]
        ang = float(np.arctan2(d[1], d[0]) + np.pi / 2)
        c, s = np.cos(ang), np.sin(ang)
        r = p @ np.array([[c, -s], [s, c]])
        lo, hi = r.min(0), r.max(0)
        mid, size = (lo + hi) / 2, float((hi - lo).max())
        mid[1] -= 0.1 * size
        cx = c * mid[0] - s * mid[1]
        cy = s * mid[0] + c * mid[1]
        return cx, cy, size * 2.0, ang

    def _follow(self, img, scale, roi):
        """(hand, box for the next picture), or (None, None) when the hand is not there."""
        hand = self._landmarks(img, scale, roi) if roi else None
        if hand is None:
            return None, None
        new = self._roi_from(hand.pts)
        if not 0.4 < new[2] / roi[2] < 2.5:         # a hand cannot change size this much in one frame
            return None, None
        return hand, new

    def __call__(self, img, scale=1.0, detect=True):
        """Returns the first Hand or None, and leaves the second one in self.other.
        img may be a reduced decode; scale maps it to full size."""
        self.n += 1
        hand, self.roi = self._follow(img, scale, self.roi)
        self.other, self.roi2 = self._follow(img, scale, self.roi2)
        if hand and self.other and same(self.roi, self.roi2, 0.15):     # both boxes slid onto one hand
            self.other = self.roi2 = None
        # Look for hands every frame while there is none, and 4 times a second for a second one.
        if detect and (hand is None or self.two and self.other is None and self.n % 8 == 0):
            for roi in self.find_palms(img, scale, [r for r in (self.roi, self.roi2) if r], 1 + (self.two and hand is None)):
                if hand is None:
                    hand, self.roi = self._follow(img, scale, roi)
                elif self.other is None and self.two:
                    self.other, self.roi2 = self._follow(img, scale, roi)
        # Not found: look again in the other tone. On washed-out test pictures this found 14 of 21 hands, not 6.
        self.miss = 0 if hand else self.miss + 1
        if self.miss and self.miss % 3 == 0:
            self.dim = not self.dim
        # The first hand left and stayed away for a third of a second: the second one takes over.
        self.gone = 0 if hand else self.gone + 1
        if self.gone > 10 and self.other:
            hand, self.roi, self.other, self.roi2, self.gone = self.other, self.roi2, None, None, 0
        return hand

    def smallest(self):
        """Size of the smallest box being followed, or None. Small hands need the full picture."""
        return min((r[2] for r in (self.roi, self.roi2) if r), default=None)
