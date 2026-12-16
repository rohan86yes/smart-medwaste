import io

import pytest
from PIL import Image

from smartwaste.app import create_app
from smartwaste.config import CATEGORIES, SAMPLES_DIR


@pytest.fixture
def client():
    app = create_app(db_path=":memory:")
    app.testing = True
    return app.test_client()


def png_bytes(path):
    buf = io.BytesIO()
    Image.open(path).save(buf, "PNG")
    buf.seek(0)
    return buf


def test_dashboard_loads(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Smart Medical Waste Segregation" in r.data


def test_classify_returns_bin(client):
    sample = sorted(SAMPLES_DIR.glob("*.png"))[0]
    r = client.post("/api/classify", data={"image": (png_bytes(sample), "x.png")}, content_type="multipart/form-data")
    assert r.status_code == 200
    j = r.get_json()
    assert j["category"] in CATEGORIES
    assert j["bin_colour"] in {"Yellow", "Red", "White", "Blue", "Black"}
    assert 0 <= j["confidence"] <= 1
    assert len(j["top3"]) == 3
    recs = client.get("/api/records").get_json()["records"]
    assert len(recs) == 1


def test_samples_mostly_correct(client):
    samples = sorted(SAMPLES_DIR.glob("*.png"))
    right = 0
    for s in samples:
        j = client.post("/api/classify", data={"image": (png_bytes(s), s.name)}, content_type="multipart/form-data").get_json()
        right += s.name.startswith(j["category"])
    assert right / len(samples) >= 0.7


def test_classify_rejects_bad_input(client):
    assert client.post("/api/classify").status_code == 400
    r = client.post("/api/classify", data={"image": (io.BytesIO(b"hello"), "a.txt")}, content_type="multipart/form-data")
    assert r.status_code == 400
    r = client.post("/api/classify", data={"image": (io.BytesIO(b"not an image"), "a.png")}, content_type="multipart/form-data")
    assert r.status_code == 400


def test_bin_reading_and_alerts(client):
    # BIN-R1 is 60 cm deep: 30 cm distance = 50% full
    j = client.post("/api/bins/BIN-R1/reading", json={"distance_cm": 30}).get_json()
    assert j["fill_percent"] == 50.0 and j["alert"] is None
    j = client.post("/api/bins/BIN-R1/reading", json={"distance_cm": 9}).get_json()  # 85%
    assert j["alert"]["level"] == "warning"
    j = client.post("/api/bins/BIN-R1/reading", json={"distance_cm": 8}).get_json()  # still warning, no duplicate
    assert j["alert"] is None
    j = client.post("/api/bins/BIN-R1/reading", json={"fill_percent": 97}).get_json()
    assert j["alert"]["level"] == "critical"
    assert len(client.get("/api/alerts").get_json()) == 2

    client.post("/api/bins/BIN-R1/collect")
    assert client.get("/api/alerts").get_json() == []
    r1 = next(b for b in client.get("/api/bins").get_json() if b["bin_id"] == "BIN-R1")
    assert r1["fill_percent"] == 0 and r1["state"] == "ok"


def test_bad_bin_requests(client):
    assert client.post("/api/bins/NOPE/reading", json={"fill_percent": 10}).status_code == 404
    assert client.post("/api/bins/BIN-R1/reading", json={}).status_code == 400
    assert client.post("/api/bins/BIN-R1/reading", json={"distance_cm": "abc"}).status_code == 400


def test_possible_sharp_goes_to_sharps_bin(client):
    # whenever the model sees a real chance of a needle, the item must go to the White sharps bin
    from smartwaste.classifier import WasteClassifier
    clf = WasteClassifier()
    for s in sorted(SAMPLES_DIR.glob("*.png")):
        r = clf.predict(Image.open(s))
        p_needle = next((t["confidence"] for t in r["top3"] if t["category"] == "needle"), 0)
        if r["category"] == "needle" or p_needle >= 0.20:
            assert r["bin_colour"] == "White", s.name
