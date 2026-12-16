"""Flask web dashboard + REST API.

Run:  python -m smartwaste.app      then open http://127.0.0.1:5050
"""
import threading

from flask import Flask, abort, jsonify, render_template, request, send_from_directory

from .classifier import WasteClassifier
from .config import ALERT_THRESHOLD, BINS, CATEGORIES, CRITICAL_THRESHOLD, MODEL_PATH, SAMPLES_DIR
from .db import Store

ALLOWED = {"png", "jpg", "jpeg", "webp", "bmp"}


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
    store = Store(db_path) if db_path else Store()
    lock = threading.Lock()

    if not MODEL_PATH.exists():
        raise SystemExit("No trained model found. Run:  python -m smartwaste.generate_dataset  then  python -m smartwaste.train")
    clf = WasteClassifier()

    @app.get("/")
    def index():
        samples = sorted(p.name for p in SAMPLES_DIR.glob("*.png")) if SAMPLES_DIR.exists() else []
        return render_template(
            "index.html", categories=CATEGORIES, samples=samples, model_acc=clf.meta.get("test_accuracy"),
            alert_threshold=ALERT_THRESHOLD, critical_threshold=CRITICAL_THRESHOLD,
        )

    @app.get("/samples/<path:name>")
    def sample(name):
        return send_from_directory(SAMPLES_DIR, name)

    # ---------- AI / ML classification
    @app.post("/api/classify")
    def classify():
        f = request.files.get("image")
        if f is None or f.filename == "":
            return jsonify(error="Send an image file in the 'image' field"), 400
        ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
        if ext not in ALLOWED:
            return jsonify(error=f"Unsupported file type '{ext}'"), 400
        try:
            result = clf.predict_bytes(f.read())
        except Exception:
            return jsonify(error="Could not read that image"), 400
        bin_info = BINS[result["bin_id"]]
        result["bin_location"] = bin_info["location"]
        with lock:
            store.add_classification(result, source=request.form.get("source", "upload"))
            # warn the worker if the recommended bin is already full
            status = next(b for b in store.bin_status() if b["bin_id"] == result["bin_id"])
        result["bin_fill_percent"] = status["fill_percent"]
        result["bin_state"] = status["state"]
        return jsonify(result)

    # ---------- IoT
    @app.post("/api/bins/<bin_id>/reading")
    def bin_reading(bin_id):
        if bin_id not in BINS:
            abort(404)
        data = request.get_json(silent=True) or {}
        height = BINS[bin_id]["height_cm"]
        if "distance_cm" in data:  # ultrasonic sensor measures distance from lid to waste surface
            try:
                dist = float(data["distance_cm"])
            except (TypeError, ValueError):
                return jsonify(error="distance_cm must be a number"), 400
            fill = (height - dist) / height * 100
        elif "fill_percent" in data:
            try:
                fill, dist = float(data["fill_percent"]), None
            except (TypeError, ValueError):
                return jsonify(error="fill_percent must be a number"), 400
        else:
            return jsonify(error="Send distance_cm or fill_percent"), 400
        with lock:
            fill, alert = store.add_reading(bin_id, fill, dist)
        return jsonify(bin_id=bin_id, fill_percent=round(fill, 1), alert=alert)

    @app.post("/api/bins/<bin_id>/collect")
    def collect(bin_id):
        if bin_id not in BINS:
            abort(404)
        with lock:
            store.collect(bin_id)
        return jsonify(ok=True, bin_id=bin_id)

    @app.get("/api/bins")
    def bins():
        with lock:
            return jsonify(store.bin_status())

    @app.get("/api/alerts")
    def alerts():
        with lock:
            return jsonify(store.open_alerts())

    @app.get("/api/records")
    def records():
        with lock:
            return jsonify(records=store.recent_classifications(), counts=store.category_counts())

    return app


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5050)
    a = ap.parse_args()
    create_app().run(host=a.host, port=a.port, threaded=True)
