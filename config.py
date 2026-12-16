"""Shared settings: waste categories, bin colours and IoT thresholds.

Bin colours follow India's Bio-Medical Waste Management Rules, 2016:
  Yellow - anatomical waste, soiled dressings, cotton, swabs
  Red    - contaminated recyclable plastics (tubing, syringes without needles, gloves)
  White  - sharps, in a translucent puncture-proof container
  Blue   - glassware and metallic implants
General (non-infectious) waste does not go into BMW bins; it goes to a black bin.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATASET_DIR = DATA_DIR / "dataset"
SAMPLES_DIR = DATA_DIR / "samples"
MODEL_PATH = ROOT / "models" / "waste_classifier.joblib"
DB_PATH = DATA_DIR / "smartwaste.db"

IMAGE_SIZE = 64  # images are resized to IMAGE_SIZE x IMAGE_SIZE before feature extraction

# category -> (readable name, bin colour, short handling note)
CATEGORIES = {
    "syringe": ("Syringe (needle removed)", "Red", "Contaminated plastic. Goes for autoclaving and recycling."),
    "gloves": ("Used gloves", "Red", "Contaminated plastic. Goes for autoclaving and recycling."),
    "iv_tubing": ("IV tubing / catheter", "Red", "Contaminated plastic. Goes for autoclaving and recycling."),
    "needle": ("Needle / sharp", "White", "Sharps. Puncture-proof container only, never loose in a bag."),
    "soiled_dressing": ("Soiled dressing / gauze", "Yellow", "Infectious. Sent for incineration."),
    "glass_vial": ("Glass vial / ampoule", "Blue", "Glassware. Disinfect, then send for recycling."),
    "general_waste": ("General waste (paper, wrappers)", "Black", "Non-infectious. Municipal waste stream."),
}

# Smart bins installed in one ward. height_cm is the inside depth seen by the ultrasonic sensor.
BINS = {
    "BIN-Y1": {"colour": "Yellow", "location": "Ward 3 - Dressing room", "height_cm": 60, "capacity_l": 50},
    "BIN-R1": {"colour": "Red", "location": "Ward 3 - Treatment area", "height_cm": 60, "capacity_l": 50},
    "BIN-W1": {"colour": "White", "location": "Ward 3 - Injection counter", "height_cm": 30, "capacity_l": 5},
    "BIN-B1": {"colour": "Blue", "location": "Ward 3 - Pharmacy corner", "height_cm": 45, "capacity_l": 25},
    "BIN-K1": {"colour": "Black", "location": "Ward 3 - Corridor", "height_cm": 60, "capacity_l": 60},
}

COLOUR_TO_BIN = {b["colour"]: bin_id for bin_id, b in BINS.items()}

ALERT_THRESHOLD = 80     # % full -> collection alert
CRITICAL_THRESHOLD = 95  # % full -> stop using this bin
MIN_CONFIDENCE = 0.55    # below this the system asks the worker to check by hand
# Safety rule: if the model gives a needle/sharp at least this much probability, treat the item
# as a sharp. A needle in a red bag can injure a waste handler, so we err on the safe side.
SHARP_SAFETY_PROB = 0.20
