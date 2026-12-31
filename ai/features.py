"""Feature engineering: one screening session -> a fixed-length numeric vector for machine learning.

Missing tests become NaN (the model pipeline imputes them and adds "was missing" indicator columns).
No personal identifiers are used as features.
"""

from __future__ import annotations

import math

from ai.nlp import analyse

FEATURES: list[tuple[str, str]] = [
    ("va_worse", "Worse-eye distance acuity (logMAR)"),
    ("va_better", "Better-eye distance acuity (logMAR)"),
    ("va_diff", "Difference between eyes (logMAR)"),
    ("pinhole_gain", "Pinhole improvement (logMAR)"),
    ("near_n", "Near vision (N size)"),
    ("contrast_worse", "Worse-eye contrast sensitivity (logCS)"),
    ("colour_defect", "Colour plates suggest difficulty (0/1)"),
    ("amsler_abnormal", "Amsler grid abnormal in any eye (0/1)"),
    ("astig_flag", "Astigmatism dial difference (0/1)"),
    ("age", "Age (years)"),
    ("diabetes", "Diabetes (0/1)"),
    ("glaucoma_risk", "Glaucoma personal or family history (0/1)"),
    ("urgent_symptoms", "Urgent symptoms reported (count)"),
    ("nlp_triage", "Symptom text triage (0 none - 3 emergency)"),
    ("quality_index", "Test quality index (0-100)"),
]
FEATURE_NAMES = [f for f, _ in FEATURES]
FEATURE_LABELS = dict(FEATURES)
NAN = float("nan")
TRIAGE_SCORE = {"none": 0, "routine": 1, "urgent": 2, "emergency": 3}


def _num(x) -> float:
    try:
        return float(x) if x is not None else NAN
    except (TypeError, ValueError):
        return NAN


def extract(payload: dict) -> dict[str, float]:
    """Return {feature: value}; NaN for anything not measured."""
    from models.patient import URGENT_SYMPTOMS
    from models.reliability import assess

    res = dict(payload.get("results") or {})
    patient = res.get("patient") or {}
    va = res.get("visual_acuity") or {}
    eyes = [_num((va.get(e) or {}).get("logmar")) for e in ("right", "left")]
    eyes_ok = [v for v in eyes if not math.isnan(v)]
    gains = []
    for e in ("right", "left"):
        a, p = (va.get(e) or {}).get("logmar"), (va.get(f"{e}_pinhole") or {}).get("logmar")
        if a is not None and p is not None:
            gains.append(a - p)
    nv = res.get("near_vision") or {}
    near = [_num((nv.get(e) or {}).get("n_size")) for e in ("both", "right", "left")]
    near = [v for v in near if not math.isnan(v)]
    cs = res.get("contrast") or {}
    cvals = [_num((cs.get(e) or {}).get("logcs")) for e in ("right", "left", "both")]
    cvals = [v for v in cvals if not math.isnan(v)]
    cv = res.get("colour_vision") or {}
    am = res.get("amsler") or {}
    ast = res.get("astigmatism") or {}
    hist = set(patient.get("ocular_history") or []) | set(patient.get("family_history") or [])
    text = patient.get("symptom_text") or ""
    return {
        "va_worse": max(eyes_ok) if eyes_ok else NAN,
        "va_better": min(eyes_ok) if eyes_ok else NAN,
        "va_diff": abs(eyes[0] - eyes[1]) if len(eyes_ok) == 2 else NAN,
        "pinhole_gain": max(gains) if gains else NAN,
        "near_n": max(near) if near else NAN,
        "contrast_worse": min(cvals) if cvals else NAN,
        "colour_defect": NAN if not cv or cv.get("status") == "invalid" else float(cv.get("status") == "possible_difficulty"),
        "amsler_abnormal": NAN if not am else float(any((r or {}).get("status") == "abnormality_reported" for r in am.values())),
        "astig_flag": NAN if not ast else float(any((r or {}).get("status") in ("possible_astigmatism", "irregular_pattern") for r in ast.values())),
        "age": _num(patient.get("age")),
        "diabetes": NAN if not patient else float("Diabetes" in (patient.get("medical_history") or [])),
        "glaucoma_risk": NAN if not patient else float("Glaucoma" in hist),
        "urgent_symptoms": NAN if not patient else float(len(set(patient.get("symptoms") or []) & URGENT_SYMPTOMS)),
        "nlp_triage": float(TRIAGE_SCORE[analyse(text).triage]) if text else NAN,
        "quality_index": float(assess(payload)["index"]),
    }


def vector(payload: dict) -> list[float]:
    f = extract(payload)
    return [f[n] for n in FEATURE_NAMES]
