"""Train the waste classifier on data/dataset/<category>/*.(png|jpg|jpeg).

Usage:  python -m smartwaste.train
Writes models/waste_classifier.joblib and models/report.txt
"""
import time

import joblib
import numpy as np
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.calibration import CalibratedClassifierCV
from sklearn.svm import SVC

from .classifier import extract_features
from .config import CATEGORIES, DATASET_DIR, MODEL_PATH


def load_dataset():
    X, y = [], []
    for cat in CATEGORIES:
        folder = DATASET_DIR / cat
        files = [p for p in sorted(folder.glob("*")) if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
        if not files:
            raise SystemExit(f"No images in {folder}. Run: python -m smartwaste.generate_dataset")
        for p in files:
            X.append(extract_features(Image.open(p)))
            y.append(cat)
    return np.array(X), np.array(y)


def main():
    t0 = time.time()
    print("Extracting features...")
    X, y = load_dataset()
    print(f"  {len(y)} images, {X.shape[1]} features each")
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=7)

    # CalibratedClassifierCV gives proper class probabilities, which the dashboard shows as confidence
    svm = SVC(kernel="rbf", C=10, gamma="scale")
    model = make_pipeline(StandardScaler(), CalibratedClassifierCV(svm, cv=5, ensemble=False))
    print("Training SVM...")
    model.fit(Xtr, ytr)

    pred = model.predict(Xte)
    acc = float((pred == yte).mean())
    labels = list(CATEGORIES)
    report = classification_report(yte, pred, labels=labels, digits=3)
    cm = confusion_matrix(yte, pred, labels=labels)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "meta": {"test_accuracy": acc, "n_train": len(ytr), "n_test": len(yte)}}, MODEL_PATH, compress=3)

    text = [f"Test accuracy: {acc:.3f}  (train {len(ytr)}, test {len(yte)})", "", report, "Confusion matrix (rows = true, cols = predicted):",
            "  " + " ".join(f"{c[:6]:>7s}" for c in labels)]
    for c, row in zip(labels, cm):
        text.append(f"{c[:6]:>6s} " + " ".join(f"{v:7d}" for v in row))
    (MODEL_PATH.parent / "report.txt").write_text("\n".join(text) + "\n")
    print("\n".join(text))
    print(f"Model saved to {MODEL_PATH}  ({time.time() - t0:.1f}s)")


if __name__ == "__main__":
    main()
