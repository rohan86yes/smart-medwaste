# AI and IoT-Based Smart Medical Waste Segregation System

BCS508 EVS Assignment, Semester V (CSE)

A working prototype. You give it a photo of a waste item and it tells the healthcare worker which colour bin to use. Sensors on the bins report how full they are, and a web dashboard shows the bin levels and raises an alert when a bin needs to be emptied.

Bin colours follow India's Bio-Medical Waste Management Rules, 2016:

| Bin | What goes in | Example items in this project |
|---|---|---|
| Yellow | Infectious waste, soiled dressings, anatomical waste | blood-stained gauze |
| Red | Contaminated recyclable plastics | syringes (needle removed), gloves, IV tubing |
| White | Sharps, in a puncture-proof container | needles, blades |
| Blue | Glassware | vials, ampoules |
| Black | General non-infectious waste | paper, wrappers |

## How to run it

You need Python 3.10 or newer.

**macOS / Linux**

```bash
cd smart-medwaste
chmod +x run.sh
./run.sh
```

**Windows:** double-click `run.bat`

The first run installs the packages, generates the demo dataset and trains the model. That takes about a minute. After that it starts straight away. Open **http://127.0.0.1:5050** in your browser.

(The port is 5050 and not 5000 because macOS uses port 5000 for AirPlay.)

### Running each part by hand

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m smartwaste.generate_dataset      # 1. make the labelled image dataset
python -m smartwaste.train                 # 2. train the classifier
python -m smartwaste.app                   # 3. start the dashboard (terminal 1)
python -m smartwaste.sensor_simulator --start-random   # 4. IoT sensor feed (terminal 2)
python -m pytest -q                        # run the tests
```

## Using the dashboard

1. **Identify waste:** upload a photo, use your laptop camera, or click one of the sample images. You get the waste category, the confidence, which bin to use and where that bin is, and how that waste gets treated afterwards.
2. **Smart bins:** live fill levels for the five bins. They update every 3 seconds from the sensor simulator.
3. **Collection alerts:** a warning at 80% full and a critical alert at 95%. Click "Mark collected" on a bin to empty it.
4. **Records:** every classification is saved with the time, the result and the bin.

## How it works

```
Medical waste -> Camera -> Computer Vision (features) -> ML model (SVM) -> Waste category
   -> Safety rules -> Bin recommendation -> Worker puts it in the bin
Smart bins -> Ultrasonic sensors -> IoT readings -> Flask server + SQLite -> Dashboard + alerts
```

**Computer vision.** Each image is shrunk to 64x64. Two kinds of features are pulled out of it: HOG (histogram of oriented gradients), which describes shape and edges, and an HSV colour histogram, which picks up things like blood stains, blue gloves and amber glass.

**Machine learning.** A Support Vector Machine (RBF kernel, scikit-learn) is trained on the labelled images. Its outputs are calibrated, so the dashboard can show a real confidence value.

**Safety rules.** A needle that ends up in a red bag can injure a waste handler, so the system doesn't just go with the top guess:
- if the model gives a needle 20% or more probability, the item goes to the White sharps container and is flagged for a manual check
- if the confidence is below 55%, the worker is asked to check the item by hand

**IoT.** Each bin has an ultrasonic sensor under the lid that measures the distance down to the waste. Fill % = (bin depth - distance) / bin depth. The readings are sent as JSON over HTTP. `hardware/esp32_bin_sensor/esp32_bin_sensor.ino` is the Arduino code for a real ESP32 + HC-SR04 build. In the demo, `sensor_simulator.py` sends the same JSON instead.

## Results

On the demo dataset (2,100 images, 300 per class, 80/20 train/test split) the model scores about **86% test accuracy**. Most of the mistakes are between the thin, long items: syringe, needle and IV tubing. The full report is saved to `models/report.txt` after training.

With the safety rule on, all 14 sample images end up in a safe bin: every needle goes to the sharps container.

## Limitations

- The dataset is synthetic. The images are drawn by `generate_dataset.py` because there isn't a small, freely licensed medical waste photo dataset that could be shipped with the project. It shows that the pipeline works end to end, but a model trained only on these drawings won't be reliable on real photos. To use real images, put them in `data/dataset/<category>/` (same folder names) and run `python -m smartwaste.train` again. A CNN with transfer learning (for example MobileNet) would be the next step once real photos are available.
- The sensors are simulated. The ESP32 sketch is included as a reference but hasn't been tested on actual hardware.
- It only recommends a bin. It doesn't sort the waste physically, and a trained person still makes the final call.

## Project structure

```
smart-medwaste/
├── run.sh / run.bat              one-command start
├── requirements.txt
├── smartwaste/
│   ├── config.py                 categories, bin colours, thresholds
│   ├── generate_dataset.py       builds the labelled demo image dataset
│   ├── classifier.py             computer vision features + prediction + safety rules
│   ├── train.py                  trains and evaluates the SVM
│   ├── db.py                     SQLite: records, bin readings, alerts
│   ├── app.py                    Flask web server and REST API
│   ├── sensor_simulator.py       fake IoT fill-level sensors
│   ├── templates/index.html      dashboard page
│   └── static/                   CSS and JavaScript
├── hardware/esp32_bin_sensor/    Arduino code for a real sensor node
├── data/samples/                 sample images to try
├── docs/
│   ├── architecture.png / .pdf   system architecture diagram (Q8)
│   ├── architecture.dot          diagram source (Graphviz)
│   └── dashboard_screenshot.png
└── tests/test_system.py
```

## API

| Method | Endpoint | What it does |
|---|---|---|
| POST | `/api/classify` | form field `image` → category, confidence, bin |
| POST | `/api/bins/<bin_id>/reading` | JSON `{"distance_cm": 12.5}` or `{"fill_percent": 70}` |
| POST | `/api/bins/<bin_id>/collect` | marks a bin as emptied |
| GET | `/api/bins` | current level of every bin |
| GET | `/api/alerts` | open collection alerts |
| GET | `/api/records` | recent classifications and counts per category |
