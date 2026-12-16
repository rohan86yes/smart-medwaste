"""SQLite storage for classification records, bin readings and alerts."""
import sqlite3
from datetime import datetime

from .config import ALERT_THRESHOLD, BINS, CRITICAL_THRESHOLD, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS classifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    category TEXT NOT NULL,
    label TEXT NOT NULL,
    confidence REAL NOT NULL,
    bin_id TEXT NOT NULL,
    needs_manual_check INTEGER NOT NULL,
    source TEXT
);
CREATE TABLE IF NOT EXISTS bin_readings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    bin_id TEXT NOT NULL,
    distance_cm REAL,
    fill_percent REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    bin_id TEXT NOT NULL,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    resolved INTEGER NOT NULL DEFAULT 0
);
"""


def now():
    return datetime.now().isoformat(timespec="seconds")


class Store:
    def __init__(self, path=DB_PATH):
        self.path = str(path)
        if self.path != ":memory:":
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ---- classifications
    def add_classification(self, r, source="upload"):
        self.conn.execute(
            "INSERT INTO classifications (ts, category, label, confidence, bin_id, needs_manual_check, source) VALUES (?,?,?,?,?,?,?)",
            (now(), r["category"], r["label"], r["confidence"], r["bin_id"], int(r["needs_manual_check"]), source),
        )
        self.conn.commit()

    def recent_classifications(self, limit=20):
        rows = self.conn.execute("SELECT * FROM classifications ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def category_counts(self):
        rows = self.conn.execute("SELECT category, COUNT(*) n FROM classifications GROUP BY category").fetchall()
        return {r["category"]: r["n"] for r in rows}

    # ---- bins
    def add_reading(self, bin_id, fill_percent, distance_cm=None):
        fill_percent = max(0.0, min(100.0, float(fill_percent)))
        self.conn.execute(
            "INSERT INTO bin_readings (ts, bin_id, distance_cm, fill_percent) VALUES (?,?,?,?)",
            (now(), bin_id, distance_cm, fill_percent),
        )
        alert = None
        open_alert = self.conn.execute(
            "SELECT level FROM alerts WHERE bin_id=? AND resolved=0 ORDER BY id DESC LIMIT 1", (bin_id,)
        ).fetchone()
        level = "critical" if fill_percent >= CRITICAL_THRESHOLD else "warning" if fill_percent >= ALERT_THRESHOLD else None
        # raise a new alert only when the level goes up, so the list doesn't fill with duplicates
        if level and (open_alert is None or (open_alert["level"] == "warning" and level == "critical")):
            b = BINS[bin_id]
            msg = (f"{bin_id} ({b['colour']}, {b['location']}) is {fill_percent:.0f}% full. "
                   + ("Stop using it and collect now." if level == "critical" else "Schedule collection."))
            self.conn.execute("INSERT INTO alerts (ts, bin_id, level, message) VALUES (?,?,?,?)", (now(), bin_id, level, msg))
            alert = {"level": level, "message": msg}
        self.conn.commit()
        return fill_percent, alert

    def collect(self, bin_id):
        self.conn.execute("UPDATE alerts SET resolved=1 WHERE bin_id=? AND resolved=0", (bin_id,))
        self.conn.commit()
        self.add_reading(bin_id, 0.0, BINS[bin_id]["height_cm"])

    def bin_status(self):
        out = []
        for bin_id, b in BINS.items():
            r = self.conn.execute(
                "SELECT fill_percent, ts FROM bin_readings WHERE bin_id=? ORDER BY id DESC LIMIT 1", (bin_id,)
            ).fetchone()
            fill = r["fill_percent"] if r else 0.0
            state = "critical" if fill >= CRITICAL_THRESHOLD else "warning" if fill >= ALERT_THRESHOLD else "ok"
            out.append({"bin_id": bin_id, **b, "fill_percent": round(fill, 1), "last_update": r["ts"] if r else None, "state": state})
        return out

    def open_alerts(self):
        rows = self.conn.execute("SELECT * FROM alerts WHERE resolved=0 ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]
