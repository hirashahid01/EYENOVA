"""Test-quality (reliability) rating for a screening session.

This rates HOW WELL the tests were performed — calibration, distance, answer consistency, control checks —
not whether the eyes are healthy. It is a heuristic quality index, not a measured accuracy.
"""

from __future__ import annotations


def assess(payload: dict) -> dict:
    """Return {"level": High/Medium/Low, "index": 0-100, "issues": [...], "good": [...]}."""
    res = dict(payload.get("results") or {})
    cal = payload.get("calibration")
    issues, good, index = [], [], 100

    if not cal:
        index -= 15
        issues.append("No screen calibration recorded")
    elif cal.get("approximate"):
        index -= 30
        issues.append("Standard screen size used instead of bank-card calibration")
    else:
        good.append("Screen calibrated with a bank card")

    va = res.get("visual_acuity") or {}
    for key, r in va.items():
        if not r or key.endswith("_pinhole"):
            continue
        if r.get("distance_m", 3) < 2:
            index -= 10
            issues.append(f"{key.title()} eye tested closer than 2 m")
        miss = r.get("inconsistent_misses", 0)
        if miss >= 2:
            index -= 20
            issues.append(f"{key.title()} eye: answers were inconsistent (missed large letters)")
        elif miss == 1:
            index -= 8
            issues.append(f"{key.title()} eye: one unexpected miss on a large line")
    if va and not any(i.startswith(("Right", "Left", "Both")) for i in issues):
        good.append("Acuity answers were consistent")

    cv = res.get("colour_vision")
    if cv:
        if cv.get("status") == "invalid":
            index -= 25
            issues.append("Colour control plate missed — colour result not reliable")
        else:
            good.append("Colour control plates passed")

    for name, data in (("Astigmatism", res.get("astigmatism") or {}), ("Amsler", res.get("amsler") or {})):
        if any((r or {}).get("status") == "inconclusive" for r in data.values()):
            index -= 10
            issues.append(f"{name}: answer was 'not sure'")

    for test, c in (res.get("camera_check") or {}).items():
        if test == "system_check" or c.get("seconds", 0) < 10:
            continue
        name = test.replace("_", " ").capitalize()
        if c["face_pct"] < 60:
            index -= 8
            issues.append(f"{name}: camera saw a face only {c['face_pct']}% of the time")
        elif c.get("in_range_pct") is not None and c["in_range_pct"] < 60:
            index -= 10
            issues.append(f"{name}: camera measured about {c['avg_distance_cm']} cm, the test needs {c['target_cm']:.0f} cm")
        elif c.get("in_range_pct") is not None:
            good.append(f"{name}: camera confirmed the viewing distance")
        if c.get("several_faces_pct", 0) > 30:
            index -= 5
            issues.append(f"{name}: more than one person in view")

    if not res.get("patient"):
        index -= 5
        issues.append("Patient intake not completed")
    else:
        good.append("Clinical history recorded")

    index = max(0, min(100, index))
    level = "High" if index >= 80 else "Medium" if index >= 55 else "Low"
    return {"level": level, "index": index, "issues": issues, "good": good}
