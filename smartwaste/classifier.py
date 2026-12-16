"""Computer vision features + ML model for waste classification.

Each image is resized to 64x64 and turned into a feature vector:
  - HOG (histogram of oriented gradients): captures shape and edges
    (a long thin needle vs a round glove vs a square gauze pad)
  - HSV colour histogram: captures colour cues (blood stains, blue gloves, amber glass)
An SVM (RBF kernel) is trained on these features.
"""
import io

import joblib
import numpy as np
from PIL import Image

from .config import CATEGORIES, COLOUR_TO_BIN, IMAGE_SIZE, MIN_CONFIDENCE, MODEL_PATH, SHARP_SAFETY_PROB


def hog(gray, cell=8, bins=9):
    gx = np.zeros_like(gray); gy = np.zeros_like(gray)
    gx[:, 1:-1] = gray[:, 2:] - gray[:, :-2]
    gy[1:-1, :] = gray[2:, :] - gray[:-2, :]
    mag = np.hypot(gx, gy)
    ang = (np.degrees(np.arctan2(gy, gx)) + 180) % 180  # unsigned orientation
    idx = np.minimum((ang / (180 / bins)).astype(int), bins - 1)
    h, w = gray.shape
    cy, cx = h // cell, w // cell
    hist = np.zeros((cy, cx, bins))
    for b in range(bins):
        m = np.where(idx == b, mag, 0.0)
        hist[:, :, b] = m[: cy * cell, : cx * cell].reshape(cy, cell, cx, cell).sum(axis=(1, 3))
    # 2x2 block normalisation
    feats = []
    for i in range(cy - 1):
        for j in range(cx - 1):
            blk = hist[i:i + 2, j:j + 2].ravel()
            feats.append(blk / (np.linalg.norm(blk) + 1e-6))
    return np.concatenate(feats)


def colour_hist(img, bins=8):
    hsv = np.asarray(img.convert("HSV"), dtype=np.float64)
    out = []
    for ch in range(3):
        h, _ = np.histogram(hsv[:, :, ch], bins=bins, range=(0, 256))
        out.append(h / h.sum())
    return np.concatenate(out)


def extract_features(img: Image.Image) -> np.ndarray:
    img = img.convert("RGB").resize((IMAGE_SIZE, IMAGE_SIZE), Image.BILINEAR)
    gray = np.asarray(img.convert("L"), dtype=np.float64) / 255.0
    return np.concatenate([hog(gray), colour_hist(img)])


class WasteClassifier:
    def __init__(self, model_path=MODEL_PATH):
        bundle = joblib.load(model_path)
        self.model = bundle["model"]
        self.classes = list(self.model.classes_)
        self.meta = bundle.get("meta", {})

    def predict(self, img: Image.Image) -> dict:
        x = extract_features(img).reshape(1, -1)
        probs = self.model.predict_proba(x)[0]
        order = np.argsort(probs)[::-1]
        best = self.classes[order[0]]
        conf = float(probs[order[0]])
        name, colour, note = CATEGORIES[best]
        needs_check = conf < MIN_CONFIDENCE
        p_sharp = float(probs[self.classes.index("needle")]) if "needle" in self.classes else 0.0
        sharp_override = best != "needle" and p_sharp >= SHARP_SAFETY_PROB
        if sharp_override:
            colour = "White"
            note = f"Possible sharp ({p_sharp:.0%} chance of a needle). Use the sharps container to be safe, and check by hand."
            needs_check = True
        return {
            "category": best,
            "label": name,
            "confidence": round(conf, 3),
            "bin_colour": colour,
            "bin_id": COLOUR_TO_BIN[colour],
            "handling": note,
            "sharp_safety_override": sharp_override,
            "needs_manual_check": needs_check,
            "top3": [
                {"category": self.classes[i], "label": CATEGORIES[self.classes[i]][0], "confidence": round(float(probs[i]), 3)}
                for i in order[:3]
            ],
        }

    def predict_bytes(self, data: bytes) -> dict:
        return self.predict(Image.open(io.BytesIO(data)))
