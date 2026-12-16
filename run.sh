#!/usr/bin/env bash
# One-command start for macOS / Linux:  ./run.sh
# Sets up a virtual environment, trains the model the first time, then starts
# the dashboard and the IoT sensor simulator together.
set -e
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv .venv
fi
source .venv/bin/activate
pip install -q -r requirements.txt

if [ ! -f models/waste_classifier.joblib ]; then
  echo "First run: generating demo dataset and training the model (about 30 seconds)..."
  python -m smartwaste.generate_dataset --per-class 300
  python -m smartwaste.train
fi

python -m smartwaste.app &
APP_PID=$!
trap 'kill $APP_PID 2>/dev/null' EXIT
sleep 3
echo ""
echo "Dashboard running at  http://127.0.0.1:5050"
echo "Sensor simulator is sending bin readings. Press Ctrl+C to stop everything."
echo ""
python -m smartwaste.sensor_simulator --interval 3 --start-random
