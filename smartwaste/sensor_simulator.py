"""Simulates the IoT fill-level sensors on each smart bin.

Each bin has an ultrasonic sensor (like an HC-SR04 on an ESP32) under the lid.
It measures the distance down to the waste surface and sends it to the server
every few seconds. Here we fake those readings: every bin fills up a little
at a random rate, and the server turns distance into a fill percentage.

If someone presses "Mark collected" on the dashboard, the next reading picks up
from the emptied level, because the simulator reads the current state first.

Usage:  python -m smartwaste.sensor_simulator --interval 3
"""
import argparse
import random
import time

import requests

from .config import BINS

# how quickly each bin tends to fill (% per tick); sharps fill slowly, red/yellow faster
RATES = {"BIN-Y1": (0.5, 3.0), "BIN-R1": (0.8, 3.5), "BIN-W1": (0.2, 1.5), "BIN-B1": (0.1, 1.2), "BIN-K1": (0.5, 2.5)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default="http://127.0.0.1:5050")
    ap.add_argument("--interval", type=float, default=3.0, help="seconds between readings")
    ap.add_argument("--ticks", type=int, default=0, help="stop after this many rounds (0 = run forever)")
    ap.add_argument("--start-random", action="store_true", help="start bins at random levels for a quick demo")
    args = ap.parse_args()

    if args.start_random:
        for bin_id in BINS:
            requests.post(f"{args.server}/api/bins/{bin_id}/reading", json={"fill_percent": random.uniform(20, 85)}, timeout=5)

    tick = 0
    print(f"Sending sensor readings to {args.server} every {args.interval}s. Ctrl+C to stop.")
    while args.ticks == 0 or tick < args.ticks:
        tick += 1
        current = {b["bin_id"]: b["fill_percent"] for b in requests.get(f"{args.server}/api/bins", timeout=5).json()}
        for bin_id, b in BINS.items():
            fill = min(100.0, current[bin_id] + random.uniform(*RATES[bin_id]))
            distance = b["height_cm"] * (1 - fill / 100) + random.uniform(-0.3, 0.3)  # small sensor noise
            distance = max(0.0, min(b["height_cm"], distance))
            r = requests.post(f"{args.server}/api/bins/{bin_id}/reading", json={"distance_cm": round(distance, 1)}, timeout=5).json()
            tag = f"  ALERT: {r['alert']['level']}" if r.get("alert") else ""
            print(f"[{tick:03d}] {bin_id}  distance={distance:5.1f} cm  fill={r['fill_percent']:5.1f}%{tag}")
        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
    except requests.ConnectionError:
        print("Could not reach the server. Start it first with:  python -m smartwaste.app")
