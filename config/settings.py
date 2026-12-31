"""Central configuration and shared text for EyeNova AI.

Everything that more than one module needs (paths, constants, legal copy)
lives here so it is defined exactly once.
"""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "EyeNova AI"
APP_VERSION = "1.0.0"
TAGLINE = "Preliminary vision screening, right from your browser."

ROOT_DIR = Path(__file__).resolve().parent.parent

# Streamlit Community Cloud checks the repository out under /mount/src.
ON_STREAMLIT_CLOUD = str(ROOT_DIR).replace("\\", "/").startswith("/mount/src")
ASSETS_DIR = ROOT_DIR / "assets"
DATA_DIR = ROOT_DIR / "data"

# The SQLite database path can be overridden for tests or deployment.
DB_PATH = Path(os.environ.get("EYENOVA_DB_PATH", DATA_DIR / "eyenova.db"))

# --- Calibration -----------------------------------------------------------
# ISO/IEC 7810 ID-1 card (bank / credit card) dimensions.
CARD_WIDTH_MM = 85.60
CARD_HEIGHT_MM = 53.98

# Default CSS-pixels-per-mm used ONLY to draw the initial calibration
# rectangle. CSS defines 96 px per inch (3.78 px/mm), but real devices differ,
# which is exactly why the user must calibrate.
DEFAULT_PX_PER_MM = 96 / 25.4

# --- Security --------------------------------------------------------------
PBKDF2_ITERATIONS = int(os.environ.get("EYENOVA_PBKDF2_ITERATIONS", "600000"))
MIN_PASSWORD_LENGTH = 8
MAX_LOGIN_ATTEMPTS = 5

# --- Legal copy --------------------------------------------------------------
DISCLAIMER = (
    "EyeNova AI is a screening tool, not a diagnosis. It does not give a glasses prescription and does not "
    "replace an eye examination. Your screen, lighting and distance can affect results."
)

URGENT_CARE = (
    "Get urgent help now for: sudden vision loss, new flashes or floaters, a dark curtain in your vision, "
    "sudden wavy lines, a painful red eye, or double vision."
)

PRESCRIPTION_NOTICE = (
    "EyeNova AI cannot give a glasses prescription. The glasses number check is only a rough estimate for short "
    "sight and does not measure plus numbers, CYL or AXIS. Only an eye examination can give your exact number."
)

TEST_LABELS = {
    "calibration": "Screen calibration",
    "visual_acuity": "Visual acuity",
    "colour_vision": "Colour vision",
    "amsler": "Amsler grid",
    "astigmatism": "Astigmatism",
    "contrast": "Contrast sensitivity",
    "glasses_number": "Glasses number check",
    "distance": "Screen distance",
    "blink": "Blink tracker",
}

# Clinic contact details shown on the Contact page (set by the operator; blank = hidden).
CONTACT_EMAIL = os.environ.get("EYENOVA_CONTACT_EMAIL", "")
CONTACT_WEBSITE = os.environ.get("EYENOVA_CONTACT_WEBSITE", "")
CONTACT_LOCATION = os.environ.get("EYENOVA_CONTACT_LOCATION", "Online service")
