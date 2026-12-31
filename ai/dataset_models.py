"""Models trained on real public datasets (built by scripts/train_models.py).

* Refraction models  NHANES 2005-2008 vision exam. Input: eyesight without glasses, age and a few answers.
                     Output: chance of short sight (spherical equivalent <= -1.00 D), a likely power range, and the
                     chance of astigmatism (cylinder >= 1.00 D). Ages 12 and over.
* Child myopia risk  Orinda Longitudinal Study of Myopia subset (618 children). Output: whether a child aged 5-9
                     belongs to the higher-risk group for becoming short-sighted within five years.

All are statistical estimates for education and screening. None is a prescription or a diagnosis.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "datasets"
MODEL_FILE = ROOT / "trained_models" / "dataset_models.joblib"
METRICS_FILE = ROOT / "trained_models" / "metrics.json"

VISION_FEATURES = ["logmar", "logmar_other", "age", "female", "diabetes", "wears_glasses"]
VISION_LABELS = {"logmar": "Eyesight of this eye (logMAR)", "logmar_other": "Eyesight of the other eye (logMAR)",
                 "age": "Age", "female": "Sex", "diabetes": "Diabetes", "wears_glasses": "Uses distance glasses"}
CHILD_FEATURES = ["age", "female", "sporthr", "readhr", "comphr", "studyhr", "tvhr", "mommy", "dadmy"]
CHILD_LABELS = {"age": "Age", "female": "Sex", "sporthr": "Sport / outdoor hours", "readhr": "Reading hours",
                "comphr": "Computer hours", "studyhr": "Study hours", "tvhr": "TV hours",
                "mommy": "Mother short-sighted", "dadmy": "Father short-sighted"}
MYOPIA_SE, ASTIG_CYL = -1.0, 1.0
MIN_AGE = 12
CHILD_AGES = (5, 9)

# The survey recorded eyesight on these Snellen lines only (666 = worse than 20/200).
SNELLEN = (20, 25, 30, 40, 50, 60, 80, 200)
LINES = [round(math.log10(s / 20), 3) for s in SNELLEN] + [1.3]
# Conditions that change refraction or eyesight in ways the training people did not have.
EXCLUDING_HISTORY = {"Cataract", "Eye surgery or laser", "Keratoconus"}


# --- training data ------------------------------------------------------------------------------------------
def load_nhanes(cycle: str) -> pd.DataFrame:
    """One row per eye tested WITHOUT correction. ``cycle``: "D" = 2005-06, "E" = 2007-08."""
    d = DATA_DIR / "nhanes"
    df = pd.read_sas(d / f"VIX_{cycle}.xpt")
    df = df.merge(pd.read_sas(d / f"DEMO_{cycle}.xpt")[["SEQN", "RIDAGEYR", "RIAGENDR"]], on="SEQN")
    df = df.merge(pd.read_sas(d / f"DIQ_{cycle}.xpt")[["SEQN", "DIQ010"]], on="SEQN", how="left")
    unaided = (df.VIQ220 == 2) | ((df.VIQ220 == 1) & (df.VIQ230 == 2))  # no glasses, or glasses left at home
    keep = unaided & (df.VIQ180 != 1) & (df.VIQ200 != 1) & df.VIXOCMT.isna()  # no eye surgery, no lens remarks
    df = df[keep]
    va = {s: lm for s, lm in zip((*SNELLEN, 666), LINES)}
    rows = []
    for this, other in (("R", "L"), ("L", "R")):
        sphere, cyl = df[f"VIXO{this}SM"], df[f"VIXO{this}CM"]
        part = pd.DataFrame({
            "person": df.SEQN.astype(int), "eye": this,
            "logmar": df[f"VID{this}VA"].map(va), "logmar_other": df[f"VID{other}VA"].map(va),
            "age": df.RIDAGEYR, "female": (df.RIAGENDR == 2).astype(float),
            "diabetes": df.DIQ010.map({1: 1.0, 2: 0.0, 3: 0.0}), "wears_glasses": (df.VIQ220 == 1).astype(float),
            "se": sphere + cyl / 2, "cyl": cyl,  # the survey uses plus-cylinder notation
        })
        rows.append(part[(sphere < 80) & (cyl < 80) & part.logmar.notna()])
    return pd.concat(rows, ignore_index=True)


def load_child() -> pd.DataFrame:
    import warnings

    import rdata

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df = rdata.read_rda(DATA_DIR / "myopia" / "myopia.rda")["myopia"].reset_index(drop=True)
    out = df[["age", "sporthr", "readhr", "comphr", "studyhr", "tvhr", "spheq"]].astype(float)
    out["female"] = (df.gender.astype(str) == "Female").astype(float)
    for c in ("mommy", "dadmy"):
        out[c] = (df[c].astype(str) == "Yes").astype(float)
    out["myopic"] = (df.myopic.astype(str) == "Yes").astype(int)
    return out


# --- loading the trained models ---------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def load_models() -> dict | None:
    """The trained bundle, or None when it is missing or was made with another scikit-learn version."""
    import joblib
    import sklearn

    if not MODEL_FILE.exists() or metrics().get("sklearn") != sklearn.__version__:
        return None
    bundle = joblib.load(MODEL_FILE)  # only ever a file written by scripts/train_models.py
    for m in (*(bundle["refraction"][k]["model"] for k in ("myopia", "astigmatism")), bundle["child"]["model"]):
        if "n_jobs" in getattr(m[-1] if hasattr(m, "steps") else m, "get_params", dict)():
            (m[-1] if hasattr(m, "steps") else m).set_params(n_jobs=1)  # one person at a time: threads only add delay
    return bundle


def metrics() -> dict:
    return json.loads(METRICS_FILE.read_text("utf-8")) if METRICS_FILE.exists() else {}


# --- prediction -----------------------------------------------------------------------------------------------------
def to_survey_line(logmar: float) -> float:
    """Express a measured acuity on the survey's chart: the smallest printed line the person would still read."""
    return next((lv for lv in LINES if lv >= logmar - 0.03), LINES[-1])


def predict_refraction(logmar: float, age: float, logmar_other: float | None = None, female: float | None = None,
                       diabetes: float | None = None, wears_glasses: float | None = None) -> dict | None:
    bundle = load_models()
    if bundle is None or age < MIN_AGE:
        return None
    nan = float("nan")
    x = pd.DataFrame([[to_survey_line(logmar), nan if logmar_other is None else to_survey_line(logmar_other), min(age, 85),
                       *(nan if v is None else float(v) for v in (female, diabetes, wears_glasses))]], columns=VISION_FEATURES)
    m = bundle["refraction"]
    p_myopia, p_astig = (float(m[k]["model"].predict_proba(x)[0, 1]) for k in ("myopia", "astigmatism"))
    power = m["power"]
    lo, mid, hi = (float(power[k].predict(x)[0]) for k in ("low", "mid", "high"))
    lo, hi = min(lo - power["widen"], mid), max(hi + power["widen"], mid)
    return {"logmar": logmar, "p_myopia": p_myopia, "flag_myopia": p_myopia >= m["myopia"]["threshold"],
            "p_astigmatism": p_astig, "flag_astigmatism": p_astig >= m["astigmatism"]["threshold"],
            "power": mid, "power_low": lo, "power_high": hi}


def chance_curve(acuities: list[float], age: float, wears_glasses: bool) -> list[float] | None:
    """Chance of short sight at several acuities (same in both eyes), predicted in one go."""
    bundle = load_models()
    if bundle is None or age < MIN_AGE:
        return None
    lines = [to_survey_line(v) for v in acuities]
    x = pd.DataFrame({"logmar": lines, "logmar_other": lines, "age": float(age), "female": float("nan"), "diabetes": 0.0,
                      "wears_glasses": float(wears_glasses)})[VISION_FEATURES]
    return as_float(bundle["refraction"]["myopia"]["model"].predict_proba(x)[:, 1])


def refraction_from_session(results: dict, patient: dict | None) -> dict:
    """{"eyes": {eye: prediction}, "reason": why nothing could be predicted}."""
    patient = patient or {}
    lm = {}
    for eye in ("right", "left"):
        g = (results.get("glasses_number") or {}).get(eye)
        v = (results.get("visual_acuity") or {}).get(eye)
        if g:
            lm[eye] = g["logmar"]
        elif v and str(v.get("correction", "")).startswith("Unaided"):
            lm[eye] = v["logmar"]
    if not lm:
        return {"eyes": {}, "reason": "Needs a distance test without glasses."}
    age = patient.get("age")
    if age is None:
        return {"eyes": {}, "reason": "Add your date of birth in Patient intake."}
    if age < MIN_AGE:
        return {"eyes": {}, "reason": f"This model is only for ages {MIN_AGE} and over."}
    blocked = EXCLUDING_HISTORY & set(patient.get("ocular_history") or [])
    if blocked:
        return {"eyes": {}, "reason": f"Not valid with this eye history: {', '.join(sorted(blocked))}."}
    if load_models() is None:
        return {"eyes": {}, "reason": "The trained models are not installed. Run scripts/train_models.py."}
    correction = patient.get("correction")
    common = dict(age=age, female={"Female": 1.0, "Male": 0.0}.get(patient.get("sex")),
                  diabetes=float("Diabetes" in (patient.get("medical_history") or [])),
                  wears_glasses=None if correction is None else float(correction in (
                      "Distance glasses", "Bifocal / varifocal glasses", "Contact lenses")))
    other = {"right": "left", "left": "right"}
    return {"eyes": {e: predict_refraction(v, logmar_other=lm.get(other[e]), **common) for e, v in lm.items()}, "reason": None}


def describe(eye: str, p: dict) -> str:
    """One plain sentence for the report."""
    out = f"{eye.title()} eye: {p['p_myopia'] * 100:.0f}% chance of short sight (-1.00 or stronger)"
    out += f", {p['p_astigmatism'] * 100:.0f}% chance of astigmatism (1.00 or more)"
    return out + f"; typical power for similar people {p['power_low']:+.1f} to {p['power_high']:+.1f} D."


def predict_child(answers: dict) -> dict | None:
    bundle = load_models()
    if bundle is None or not CHILD_AGES[0] <= answers["age"] <= CHILD_AGES[1]:
        return None
    m = bundle["child"]
    p = float(m["model"].predict_proba(pd.DataFrame([[float(answers[f]) for f in CHILD_FEATURES]], columns=CHILD_FEATURES))[0, 1])
    return {"score": p, "higher_risk": p >= m["threshold"], "group_rate": m["rate_high"] if p >= m["threshold"] else m["rate_low"]}


def as_float(a) -> list[float]:
    return [round(float(v), 4) for v in np.asarray(a).ravel()]
