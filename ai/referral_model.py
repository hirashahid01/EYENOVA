"""Supervised machine learning: learn the clinician's referral decision from screening results.

Data
----
Each training example is one real screening session (features from ``ai.features``) labelled with the
clinician's decision ("refer / needs eye care: yes/no") entered on the Clinical validation page.
EyeNova never invents training data: the model can only be trained once enough real labelled cases exist.

Method (scikit-learn)
---------------------
1. Candidate models  - Logistic regression (class-balanced, L2)
                     - Random forest (300 trees, class-balanced)
                     - Histogram gradient boosting (handles missing values natively)
2. Pre-processing    median imputation + missing-value indicators (+ standard scaling for logistic regression)
3. Model selection   stratified k-fold cross-validation; ROC-AUC primary metric, also balanced accuracy,
                     sensitivity, specificity and Brier score (calibration)
4. Calibration       the chosen model is wrapped in CalibratedClassifierCV (sigmoid / Platt scaling) so that
                     the output is a usable probability
5. Explanation       global: permutation importance; local: per-feature effect = change in predicted
                     probability when that feature is replaced by the training median ("what drove this")
6. Persistence       joblib bundle with a model card (data size, metrics, date, version, features)

Safety: the model output is shown as decision support for staff next to the rule-based result; it never
replaces the rule-based safety flags (e.g. urgent symptoms always trigger urgent advice).
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from ai.features import FEATURE_LABELS, FEATURE_NAMES, extract

MIN_CASES = 40          # minimum labelled sessions before training is allowed
MIN_PER_CLASS = 10      # minimum referred and not-referred cases
MODEL_VERSION = "1.0"
SEED = 42


def model_path() -> Path:
    base = Path(os.environ.get("EYENOVA_MODEL_DIR") or Path(__file__).resolve().parent.parent / "data" / "models")
    return base / "referral_model.joblib"


# --- data ----------------------------------------------------------------------------------------
def dataset_from_db(db_path=None):
    """Join clinician references (labels) with the stored screening sessions (features)."""
    from database import db

    records = {r["session_id"]: r["payload"] for r in db.list_records(db_path)}
    X, y, ids = [], [], []
    for e in db.list_validation(db_path):
        label = e["reference"].get("refer")
        payload = records.get(e["session_id"])
        if label is None or payload is None:
            continue
        f = extract(payload)
        X.append([f[n] for n in FEATURE_NAMES])
        y.append(int(bool(label)))
        ids.append(e["session_id"])
    return np.array(X, dtype=float).reshape(-1, len(FEATURE_NAMES)), np.array(y, dtype=int), ids


def readiness(y: np.ndarray) -> dict:
    pos = int(y.sum()) if len(y) else 0
    neg = int(len(y) - pos)
    ok = len(y) >= MIN_CASES and pos >= MIN_PER_CLASS and neg >= MIN_PER_CLASS
    return {"cases": int(len(y)), "referred": pos, "not_referred": neg, "ready": ok,
            "need_cases": max(0, MIN_CASES - len(y)), "need_referred": max(0, MIN_PER_CLASS - pos),
            "need_not_referred": max(0, MIN_PER_CLASS - neg)}


# --- training --------------------------------------------------------------------------------------
def candidates() -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return {
        "Logistic regression": make_pipeline(SimpleImputer(strategy="median", add_indicator=True,
                                                           keep_empty_features=True),
                                             StandardScaler(), LogisticRegression(class_weight="balanced", C=1.0,
                                                                                  max_iter=2000)),
        "Random forest": make_pipeline(SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
                                       RandomForestClassifier(n_estimators=300, min_samples_leaf=2,
                                                              class_weight="balanced", random_state=SEED)),
        "Gradient boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.08, max_iter=200,
                                                            class_weight="balanced", random_state=SEED),
    }


def _metrics(y, prob) -> dict:
    from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score

    pred = (prob >= 0.5).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    return {
        "roc_auc": float(roc_auc_score(y, prob)) if len(set(y)) > 1 else float("nan"),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "sensitivity": tp / (tp + fn) if tp + fn else float("nan"),
        "specificity": tn / (tn + fp) if tn + fp else float("nan"),
        "brier": float(brier_score_loss(y, prob)),
    }


def train(X: np.ndarray, y: np.ndarray, *, force: bool = False) -> dict:
    """Cross-validate the candidates, calibrate the best one, return a bundle (not yet saved)."""
    from sklearn.base import clone
    from sklearn.calibration import CalibratedClassifierCV
    from sklearn.inspection import permutation_importance
    from sklearn.model_selection import StratifiedKFold, cross_val_predict

    info = readiness(y)
    if not info["ready"] and not force:
        raise ValueError("Not enough labelled cases to train a reliable model.")
    k = int(max(2, min(5, info["referred"], info["not_referred"])))
    cv = StratifiedKFold(n_splits=k, shuffle=True, random_state=SEED)
    results = {}
    for name, est in candidates().items():
        prob = cross_val_predict(clone(est), X, y, cv=cv, method="predict_proba")[:, 1]
        results[name] = _metrics(y, prob)
    best = max(results, key=lambda n: (np.nan_to_num(results[n]["roc_auc"]), -results[n]["brier"]))
    model = CalibratedClassifierCV(clone(candidates()[best]), method="sigmoid", cv=k)
    model.fit(X, y)
    imp = permutation_importance(model, X, y, scoring="roc_auc", n_repeats=10, random_state=SEED)
    medians = np.nanmedian(np.where(np.isnan(X), np.nan, X), axis=0)
    return {
        "model": model,
        "features": FEATURE_NAMES,
        "medians": [None if math.isnan(m) else float(m) for m in medians],
        "card": {
            "version": MODEL_VERSION,
            "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "algorithm": best,
            "calibration": "Platt (sigmoid) via CalibratedClassifierCV",
            "cv_folds": k,
            "data": info,
            "cv_results": results,
            "importance": {FEATURE_NAMES[i]: float(imp.importances_mean[i]) for i in range(len(FEATURE_NAMES))},
            "synthetic": bool(force),
        },
    }


def save(bundle: dict, path: Path | None = None) -> Path:
    import joblib

    path = path or model_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path)
    path.with_suffix(".json").write_text(json.dumps(bundle["card"], indent=2), encoding="utf-8")
    return path


def load(path: Path | None = None) -> dict | None:
    """Load the locally trained model (only ever a file this application wrote itself)."""
    import joblib

    path = path or model_path()
    if not path.exists():
        return None
    bundle = joblib.load(path)
    if bundle.get("features") != FEATURE_NAMES:
        return None   # features changed since training: retrain required
    return bundle


# --- prediction + explanation -----------------------------------------------------------------------
def predict(bundle: dict, payload: dict) -> dict:
    f = extract(payload)
    x = np.array([[f[n] for n in FEATURE_NAMES]], dtype=float)
    model = bundle["model"]
    p = float(model.predict_proba(x)[0, 1])
    effects = []
    for i, name in enumerate(FEATURE_NAMES):
        if math.isnan(x[0, i]):
            continue
        med = bundle["medians"][i]
        x2 = x.copy()
        x2[0, i] = np.nan if med is None else med
        delta = p - float(model.predict_proba(x2)[0, 1])
        effects.append({"feature": name, "label": FEATURE_LABELS[name], "value": x[0, i], "effect": delta})
    effects.sort(key=lambda e: -abs(e["effect"]))
    band = "High" if p >= 0.7 else "Moderate" if p >= 0.3 else "Low"
    return {"probability": p, "band": band, "effects": effects[:5], "card": bundle["card"]}


def train_from_db(db_path=None) -> dict:
    X, y, _ = dataset_from_db(db_path)
    bundle = train(X, y)
    save(bundle)
    return bundle["card"]


# --- simulation for teaching / tests only (never saved, never used for a patient) ---------------------
def simulated_dataset(n: int = 200, seed: int = 0):
    """Virtual patients whose 'clinician label' follows documented screening rules plus label noise.

    Used only to demonstrate and test the training pipeline. The AI Lab marks it SIMULATION.
    """
    rng = np.random.default_rng(seed)
    X = np.full((n, len(FEATURE_NAMES)), np.nan)
    col = {name: i for i, name in enumerate(FEATURE_NAMES)}
    worse = np.clip(rng.gamma(2.0, 0.12, n) - 0.05, -0.2, 1.2)
    better = np.clip(worse - np.abs(rng.normal(0.05, 0.08, n)), -0.2, 1.2)
    age = rng.integers(18, 85, n).astype(float)
    X[:, col["va_worse"]], X[:, col["va_better"]], X[:, col["va_diff"]] = worse, better, worse - better
    X[:, col["age"]] = age
    X[:, col["near_n"]] = np.where(age > 45, rng.choice([5, 6, 8, 10], n), rng.choice([5, 5, 6], n))
    X[:, col["contrast_worse"]] = np.clip(rng.normal(1.75, 0.15, n) - 0.4 * np.clip(worse, 0, None), 0.6, 2.0)
    X[:, col["colour_defect"]] = rng.random(n) < 0.06
    X[:, col["amsler_abnormal"]] = rng.random(n) < 0.04 + 0.002 * np.clip(age - 50, 0, None)
    X[:, col["astig_flag"]] = rng.random(n) < 0.2
    X[:, col["diabetes"]] = rng.random(n) < 0.12
    X[:, col["glaucoma_risk"]] = rng.random(n) < 0.08
    X[:, col["urgent_symptoms"]] = rng.poisson(0.15, n)
    X[:, col["nlp_triage"]] = np.where(rng.random(n) < 0.5, np.nan, rng.choice([0, 1, 1, 2, 3], n))
    X[:, col["quality_index"]] = rng.integers(45, 101, n)
    # Missing tests, as in real sessions
    for name in ("contrast_worse", "near_n", "colour_defect"):
        X[rng.random(n) < 0.25, col[name]] = np.nan
    rule = ((worse > 0.3) | (X[:, col["va_diff"]] >= 0.2) | (X[:, col["amsler_abnormal"]] == 1)
            | (X[:, col["urgent_symptoms"]] > 0) | (np.nan_to_num(X[:, col["nlp_triage"]]) >= 2)
            | ((X[:, col["diabetes"]] == 1) & (age > 40)))
    flip = rng.random(n) < 0.08     # clinicians disagree with the rules sometimes
    y = np.where(flip, ~rule, rule).astype(int)
    return X, y
