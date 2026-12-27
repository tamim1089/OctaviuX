"""Face tracking: Google's MediaPipe face models run directly on OpenVINO.

A small detector finds the face once, then the landmark model follows it from crop to crop
(Kartynnik et al. 2019, arXiv 1907.06724). Out come three numbers that a weak camera can read well:
where the head points, how far it is tilted, and how far the mouth is open.
"""
import cv2
import numpy as np
import openvino as ov

from .tracker import MODELS, Tracker, anchors

FIND, LM = 128, 256
# Points that stay put when the mouth moves: eye corners, nose, forehead, temples.
RIGID = np.array([33, 133, 263, 362, 168, 6, 197, 195, 5, 4, 1, 10, 151, 9, 8, 67, 297, 109, 338,
                  54, 284, 103, 332, 127, 356, 162, 389, 234, 454, 21, 251, 98, 327, 193, 417])
LIPS = (13, 14)                                      # inner edge of the upper and lower lip
EYES = (33, 263)                                     # outer corners
DRAWN = [168, 6, 197, 195, 4] + [78, 81, 13, 311, 308, 402, 14, 178, 78]      # nose line, then the mouth
LINES = [(i, i + 1) for i in range(4)] + [(i, i + 1) for i in range(5, 13)]


class Face:
    __slots__ = ("pts", "lines", "turn", "tilt", "mouth", "size", "score")

    def __init__(self, p, score, ref):
        self.score, self.lines = score, LINES
        self.pts = p[DRAWN, :2].copy()
        self.size = float(np.linalg.norm(p[EYES[0]] - p[EYES[1]]))              # distance between the eyes, px
        self.mouth = float(np.linalg.norm(p[LIPS[0]] - p[LIPS[1]])) / self.size
        # Best rotation from the resting face to this one (Kabsch 1976). It uses 35 points, so the
        # error of one point hardly matters.
        a = p[RIGID] - p[RIGID].mean(0)
        u, _, vt = np.linalg.svd(a.T @ ref)
        r = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]) @ vt
        x, y, z = r[:, 2]                                                      # from the nose into the head
        self.turn = float(np.degrees(np.arctan2(-x, z))), float(np.degrees(np.arctan2(-y, z)))     # to the picture's right, down
        self.tilt = float(np.degrees(np.arctan2(r[1, 0], r[0, 0])))


class FaceTracker(Tracker):
    """Same calls as the hand tracker, so the main loop does not care which one it drives."""

    def __init__(self, threads=1, min_presence=0.5, min_face=0.5):
        core = ov.Core()
        cfg = {"PERFORMANCE_HINT": "LATENCY", "INFERENCE_NUM_THREADS": threads, "NUM_STREAMS": 1}
        self.find = core.compile_model(str(MODELS / "face_detector.tflite"), "CPU", cfg).create_infer_request()
        m = core.read_model(str(MODELS / "face_landmarks_detector.tflite"))
        m.reshape([1, LM, LM, 3])
        self.lm = core.compile_model(m, "CPU", cfg).create_infer_request()
        self.ref = np.load(MODELS / "face_shape.npy")
        self.anchors = anchors((16, 2), (8, 6))
        self.min_presence, self.min_face = min_presence, min_face
        self.luts, self.two = {}, False
        self.reset()

    def find_face(self, img, scale):
        """The crop around the biggest clear face, or None."""
        h, w = img.shape[:2]
        s = FIND / max(h, w)
        nh, nw = round(h * s), round(w * s)
        small = self.enhance(cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA))
        top, left = (FIND - nh) // 2, (FIND - nw) // 2
        x = np.zeros((1, FIND, FIND, 3), np.float32)
        x[0, top:top + nh, left:left + nw] = small[..., ::-1] * (1 / 127.5) - 1
        self.find.infer({0: x}, share_inputs=True)
        raw, score = self.find.get_output_tensor(0).data[0], self.find.get_output_tensor(1).data[0, :, 0]
        good = np.flatnonzero(score > np.log(self.min_face / (1 - self.min_face)))
        if not len(good):
            return None
        i = good[np.argmax(raw[good, 2])]                  # the nearest person drives, not somebody behind
        box = raw[i] / FIND
        a, k, o = self.anchors[i], FIND / s * scale, np.array([left, top]) / FIND
        r, l = box[4:6], box[6:8]                          # the two eyes
        cx, cy = (box[:2] + a - o) * k
        return float(cx), float(cy), float(max(box[2:4]) * 1.5 * k), float(np.arctan2(l[1] - r[1], l[0] - r[0]))

    def _face(self, img, scale, roi):
        crop, M = self.cut(img, scale, roi, LM)
        self.glow = float(crop[64:192:4, 64:192:4].mean())
        x = self.enhance(crop)[None, ..., ::-1].astype(np.float32) * (1 / 255.0)
        self.lm.infer({0: x}, share_inputs=True)
        score = 1 / (1 + np.exp(-float(self.lm.get_output_tensor(1).data.reshape(-1)[0])))
        if score < self.min_presence:
            return None, None
        p = self.lm.get_output_tensor(0).data.reshape(478, 3).copy()
        p[:, :2] = p[:, :2] @ M[:, :2].T + M[:, 2]
        p[:, 2] *= roi[2] / LM
        lo, hi = p[:, :2].min(0), p[:, :2].max(0)
        d = p[EYES[1], :2] - p[EYES[0], :2]
        c = (lo + hi) / 2
        return Face(p, score, self.ref), (float(c[0]), float(c[1]), float((hi - lo).max()) * 1.5, float(np.arctan2(d[1], d[0])))

    def smallest(self):
        return self.roi and 2 * self.roi[2]        # half the picture was as steady as all of it, so save the decoding

    def __call__(self, img, scale=1.0):
        face, self.roi = self._face(img, scale, self.roi) if self.roi else (None, None)
        if face is None:
            # The whole picture finds you up to about 1 m. Further away, a square part of it shows you larger.
            side = img.shape[0]
            left = max(0, img.shape[1] - side) * (1, 0, 2)[self.miss % 3] // 2
            for x0, n in ((0, None), (left, side)):
                if roi := self.find_face(img[:, x0:][:, :n], scale):
                    face, self.roi = self._face(img, scale, (roi[0] + x0 * scale, *roi[1:]))
                    if face:
                        break
        self.miss = 0 if face else self.miss + 1
        if self.miss and self.miss % 3 == 0:
            self.dim = not self.dim
        return face
