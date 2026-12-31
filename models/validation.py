"""Clinical validation statistics: EyeNova results vs a clinician's reference examination.

Metrics follow common diagnostic-accuracy reporting (STARD):
* Continuous agreement (visual acuity, logMAR): Bland–Altman bias and 95% limits of agreement, mean absolute
  error, % within 0.1 / 0.2 logMAR (1 / 2 chart lines), Pearson r.
* Binary decisions (referral, colour defect, Amsler abnormality): sensitivity, specificity, PPV, NPV, accuracy
  with Wilson 95% confidence intervals, and Cohen's kappa.
"""

from __future__ import annotations

import math

from models.report import build_report, overall_summary

MIN_RECOMMENDED = 100  # total participants; aim for >= 35 reference-positive cases


# --- extract EyeNova's answers from a stored record --------------------------------------------
def eyenova_values(payload: dict) -> dict:
    res = {k: v for k, v in (payload.get("results") or {}).items() if k != "patient"}
    va = res.get("visual_acuity") or {}
    cv = res.get("colour_vision") or {}
    am = res.get("amsler") or {}
    level, _ = overall_summary(build_report(res))
    colour = {"possible_difficulty": "defect", "no_difficulty_detected": "normal"}.get(cv.get("status"))
    amsler = {e: ("abnormal" if (am.get(e) or {}).get("status") == "abnormality_reported" else "normal")
              for e in ("right", "left") if am.get(e)}
    return {
        "va_right": (va.get("right") or {}).get("logmar"),
        "va_left": (va.get("left") or {}).get("logmar"),
        "colour": colour,
        "amsler_right": amsler.get("right"),
        "amsler_left": amsler.get("left"),
        "refer": level == "prompt" if res else None,
    }


# --- statistics -----------------------------------------------------------------------------------
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def bland_altman(pairs: list[tuple[float, float]]) -> dict | None:
    """pairs = [(eyenova, reference)] in logMAR."""
    if len(pairs) < 2:
        return None
    diffs = [a - b for a, b in pairs]
    n = len(diffs)
    mean = sum(diffs) / n
    sd = math.sqrt(sum((d - mean) ** 2 for d in diffs) / (n - 1))
    xs, ys = [a for a, _ in pairs], [b for _, b in pairs]
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((x - mx) * (y - my) for x, y in pairs)
    sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    r = sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else None
    return {
        "n": n, "bias": mean, "sd": sd, "loa_low": mean - 1.96 * sd, "loa_high": mean + 1.96 * sd,
        "mae": sum(abs(d) for d in diffs) / n,
        "within_1_line": sum(abs(d) <= 0.1 + 1e-9 for d in diffs) / n,
        "within_2_lines": sum(abs(d) <= 0.2 + 1e-9 for d in diffs) / n,
        "pearson_r": r,
    }


def binary(pairs: list[tuple[bool, bool]]) -> dict | None:
    """pairs = [(eyenova_positive, reference_positive)]."""
    if not pairs:
        return None
    tp = sum(p and t for p, t in pairs)
    tn = sum((not p) and (not t) for p, t in pairs)
    fp = sum(p and (not t) for p, t in pairs)
    fn = sum((not p) and t for p, t in pairs)
    n = len(pairs)

    def ratio(k, m):
        return (k / m if m else None), wilson(k, m)

    sens, sens_ci = ratio(tp, tp + fn)
    spec, spec_ci = ratio(tn, tn + fp)
    ppv, ppv_ci = ratio(tp, tp + fp)
    npv, npv_ci = ratio(tn, tn + fn)
    acc, acc_ci = ratio(tp + tn, n)
    po = (tp + tn) / n
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n)
    kappa = (po - pe) / (1 - pe) if pe < 1 else None
    return {"n": n, "tp": tp, "tn": tn, "fp": fp, "fn": fn, "sensitivity": sens, "sensitivity_ci": sens_ci,
            "specificity": spec, "specificity_ci": spec_ci, "ppv": ppv, "ppv_ci": ppv_ci, "npv": npv, "npv_ci": npv_ci,
            "accuracy": acc, "accuracy_ci": acc_ci, "kappa": kappa}


def kappa_label(k: float | None) -> str:
    if k is None:
        return "—"
    return ("poor" if k < 0.2 else "fair" if k < 0.4 else "moderate" if k < 0.6 else "good" if k < 0.8
            else "very good")


def study_summary(entries: list[dict], records_by_id: dict) -> dict:
    """Combine validation entries with their EyeNova records into all study metrics."""
    va_pairs, refer, colour, amsler, rows = [], [], [], [], []
    for e in entries:
        rec = records_by_id.get(e["session_id"])
        if not rec:
            continue
        en = eyenova_values(rec["payload"])
        ref = e["reference"]
        for eye in ("right", "left"):
            a, b = en.get(f"va_{eye}"), ref.get(f"va_{eye}")
            if a is not None and b is not None:
                va_pairs.append((float(a), float(b)))
            a, b = en.get(f"amsler_{eye}"), ref.get(f"amsler_{eye}")
            if a and b:
                amsler.append((a == "abnormal", b == "abnormal"))
        if en.get("refer") is not None and ref.get("refer") is not None:
            refer.append((bool(en["refer"]), bool(ref["refer"])))
        if en.get("colour") and ref.get("colour"):
            colour.append((en["colour"] == "defect", ref["colour"] == "defect"))
        rows.append({"session_id": e["session_id"], "clinician": e["clinician"], "date": e["created_at"],
                     **{f"eyenova_{k}": v for k, v in en.items()}, **{f"ref_{k}": v for k, v in ref.items()}})
    return {"participants": len(rows), "acuity": bland_altman(va_pairs), "va_pairs": va_pairs,
            "referral": binary(refer), "colour": binary(colour), "amsler": binary(amsler), "rows": rows}
