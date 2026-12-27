"""Rebuild models/hand_landmarks_int8.xml from Google's landmark model.

  uv pip install nncf
  .venv/bin/python tools/compress.py FOLDER_OF_HAND_PHOTOS

The four output layers stay at full precision. Without that the 3D points, which decide
finger count and pinches, drift by 7% of palm length instead of 2%.
"""
import glob
import sys
from pathlib import Path

import cv2
import nncf
import numpy as np
import openvino as ov

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from octaviux import tracker as M

M.LANDMARKS = Path("/nonexistent")             # calibrate with the original model
rng, T, crops = np.random.default_rng(0), M.Tracker(), []
for f in sorted(glob.glob(sys.argv[1] + "/*.jpg")):
    im = cv2.imread(f)
    T.reset()
    hand = T(im)
    if hand is None:
        continue
    cx, cy, s, a = hand.roi
    for _ in range(70):                        # vary position, size, angle, light, noise and blur
        roi = (cx + rng.normal(0, .05) * s, cy + rng.normal(0, .05) * s, s * rng.uniform(.85, 1.2), a + rng.normal(0, .25))
        d = im.astype(np.float32) * rng.uniform(.25, 1.1) + rng.normal(0, rng.uniform(1, 6), im.shape)
        d = np.clip(d, 0, 255).astype(np.uint8)
        if rng.random() < .3:
            d = cv2.blur(d, (int(rng.integers(3, 11)), 1))
        T._landmarks(d, 1.0, roi)
        crops.append(T.crop[None, ..., ::-1].astype(np.float32) / 255)
model = ov.Core().read_model(str(M.MODELS / "hand_landmarks_detector.tflite"))
heads = []
for r in model.get_results():
    n = r.input_value(0).get_node()
    while n.get_type_name() != "MatMul":
        n = n.input_value(0).get_node()
    heads.append(n.get_friendly_name())
q = nncf.quantize(model, nncf.Dataset(crops), subset_size=len(crops), ignored_scope=nncf.IgnoredScope(names=heads))
ov.save_model(q, str(ROOT / "models/hand_landmarks_int8.xml"))
print("saved, calibrated on", len(crops), "crops")
