"""Turn saved sessions into flat rows for tables, charts and comparisons."""

from __future__ import annotations

import pandas as pd

METRIC_LABELS = {
    "va_right": "Visual acuity, right (logMAR)",
    "va_left": "Visual acuity, left (logMAR)",
    "colour": "Colour vision",
    "amsler_right": "Amsler, right",
    "amsler_left": "Amsler, left",
    "astig_right": "Astigmatism, right",
    "astig_left": "Astigmatism, left",
    "contrast": "Contrast (log CS)",
    "gn_right": "Approx. glasses number, right (D)",
    "gn_left": "Approx. glasses number, left (D)",
    "blink_rate": "Blinks per minute",
    "avg_distance": "Average screen distance (cm)",
}

_STATUS_TEXT = {
    "no_difficulty_detected": "No difficulty detected",
    "possible_difficulty": "Possible difficulty",
    "invalid": "Invalid (controls missed)",
    "no_abnormality_reported": "Normal",
    "abnormality_reported": "Abnormality reported",
    "no_difference_reported": "No difference",
    "possible_astigmatism": "Possible astigmatism",
    "irregular_pattern": "Irregular pattern",
    "inconclusive": "Inconclusive",
}


def _minus(magnitude: float | None) -> float | None:
    """Glasses number as a signed power (stored as a positive size)."""
    return None if magnitude is None else (-magnitude if magnitude else 0.0)


def flatten(session: dict) -> dict:
    """One row of headline metrics for a saved session."""
    r = session.get("results", {}) or {}
    va = r.get("visual_acuity") or {}
    am = r.get("amsler") or {}
    ast = r.get("astigmatism") or {}
    cs = r.get("contrast") or {}
    gn = r.get("glasses_number") or {}
    cs_val = next((cs[e]["logcs"] for e in ("both", "right", "left") if cs.get(e)), None)
    return {
        "id": session.get("id"),
        "date": pd.to_datetime(session.get("created_at"), utc=True, errors="coerce"),
        "source": session.get("source", "browser"),
        "summary": session.get("summary", ""),
        "va_right": (va.get("right") or {}).get("logmar"),
        "va_left": (va.get("left") or {}).get("logmar"),
        "colour": _STATUS_TEXT.get((r.get("colour_vision") or {}).get("status")),
        "amsler_right": _STATUS_TEXT.get((am.get("right") or {}).get("status")),
        "amsler_left": _STATUS_TEXT.get((am.get("left") or {}).get("status")),
        "astig_right": _STATUS_TEXT.get((ast.get("right") or {}).get("status")),
        "astig_left": _STATUS_TEXT.get((ast.get("left") or {}).get("status")),
        "contrast": cs_val,
        "gn_right": _minus((gn.get("right") or {}).get("number")),
        "gn_left": _minus((gn.get("left") or {}).get("number")),
        "blink_rate": (r.get("blink") or {}).get("blink_rate_per_min"),
        "avg_distance": (r.get("distance") or {}).get("avg_distance_cm"),
    }


def to_frame(sessions: list[dict]) -> pd.DataFrame:
    if not sessions:
        return pd.DataFrame(columns=["id", "date", "source", "summary", *METRIC_LABELS])
    df = pd.DataFrame([flatten(s) for s in sessions])
    return df.sort_values("date").reset_index(drop=True)


def compare(a: dict, b: dict) -> pd.DataFrame:
    """Side-by-side comparison of two sessions (a = earlier, b = later)."""
    fa, fb = flatten(a), flatten(b)
    rows = []
    for key, label in METRIC_LABELS.items():
        va, vb = fa.get(key), fb.get(key)
        if va is None and vb is None:
            continue
        change = ""
        if isinstance(va, (int, float)) and isinstance(vb, (int, float)):
            diff = round(vb - va, 2)
            if key.startswith("va_"):
                change = "same" if diff == 0 else ("better" if diff < 0 else "worse") + f" ({diff:+.2f})"
            elif key == "contrast":
                change = "same" if diff == 0 else ("better" if diff > 0 else "worse") + f" ({diff:+.2f})"
            else:
                change = f"{diff:+g}"
        elif va != vb:
            change = "changed"
        rows.append({"Measure": label, "Earlier": "—" if va is None else str(va), "Later": "—" if vb is None else str(vb), "Change": change or "same"})
    return pd.DataFrame(rows)
