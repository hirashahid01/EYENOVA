"""Laboratory-style result rows: test, eye, result, reference interval, flag.

Reference intervals are typical adult screening values from the literature
cited in docs/TECHNICAL.md. Flags follow laboratory convention:
``N`` normal, ``B`` borderline, ``A`` abnormal, ``I`` invalid/inconclusive.
"""

from __future__ import annotations

from models.glasses_number import HIGH_NUMBER, format_number

FLAG_TEXT = {"N": "Normal", "B": "Borderline", "A": "Abnormal", "I": "Inconclusive"}
EYE_ABBR = {"right": "RE (OD)", "left": "LE (OS)", "both": "BE (OU)"}


def _row(dept, test, eye, result, unit, ref, flag):
    return {"department": dept, "test": test, "eye": EYE_ABBR.get(eye, eye), "result": result, "unit": unit,
            "reference": ref, "flag": flag}


def lab_rows(results: dict) -> list[dict]:
    rows: list[dict] = []
    va = results.get("visual_acuity") or {}
    for key in ("right", "left", "both", "right_pinhole", "left_pinhole"):
        r = va.get(key)
        if not r:
            continue
        r = {"eye": key.replace("_pinhole", ""), "pinhole": key.endswith("_pinhole"), **r}  # older sessions lack these
        lm = r["logmar"]
        flag = "N" if lm <= 0.0 else "B" if lm <= 0.3 else "A"
        if r.get("worse_than_chart"):
            flag = "A"
        name = "Distance VA, pinhole (PH)" if r.get("pinhole") else "Distance visual acuity"
        prefix = "≤ " if r.get("ceiling_reached") else ""
        method = " · AI adaptive" if r.get("method") else ""
        rows.append(_row("Refraction / acuity", f"{name} — {r.get('correction', '')}{method}", r["eye"],
                         f"{prefix}{lm:.2f} ({r.get('snellen_metric', '—')})", "logMAR", "≤ 0.00 (6/6)", flag))
    nv = results.get("near_vision") or {}
    for e in ("both", "right", "left"):
        r = nv.get(e)
        if not r:
            continue
        n = r["n_size"]
        flag = "I" if n is None else "N" if n <= 6 else "B" if n <= 8 else "A"
        rows.append(_row("Refraction / acuity", f"Near visual acuity @ {r['distance_cm']} cm", e,
                         f"N{n}" if n else "Not read", "N-point", "N5 – N6", flag))
    ast = results.get("astigmatism") or {}
    for e in ("right", "left"):
        r = ast.get(e)
        if r:
            flag = {"no_difference_reported": "N", "inconclusive": "I"}.get(r["status"], "B")
            res = {"no_difference_reported": "All meridians equal", "inconclusive": "Inconclusive",
                   "irregular_pattern": "Irregular pattern"}.get(r["status"])
            if res is None:
                res = "Darker meridian: " + ", ".join(f"{m}°" for m in r["meridians"])
            rows.append(_row("Refraction / acuity", "Astigmatism clock dial", e, res, "—", "All meridians equal", flag))
    gn = results.get("glasses_number") or {}
    for key in ("right", "left", "right_glasses", "left_glasses"):
        r = gn.get(key)
        if not r:
            continue
        if r["with_glasses"]:
            flag = {"glasses_ok": "N", "glasses_weak": "B"}.get(r["status"], "A")
            rows.append(_row("Refraction / acuity", "Current glasses check (distance)", r["eye"], r["snellen_metric"], "—",
                             "6/7.5 or better", flag))
            continue
        if r["status"] == "estimate":
            res = f"{format_number(r['number'])} ({format_number(r['low'])} to {format_number(r['high'])})"
            flag = "A" if r["number"] >= HIGH_NUMBER else "B"
        else:
            res, flag = ("No minus number found", "N") if r["status"] == "clear" else ("No reliable number", "I")
        rows.append(_row("Refraction / acuity", "Approximate glasses number (estimate, not a prescription)", r["eye"], res,
                         "D", "0.00", flag))
    cv = results.get("colour_vision")
    if cv:
        if cv["status"] == "invalid":
            flag = "I"
        else:
            flag = "N"
        rows.append(_row("Colour vision", "Pseudoisochromatic plates — red-green", "both",
                         f"{cv['red_green_correct']}/{cv['red_green_total']}", "plates",
                         f"≥ {cv['red_green_total'] - 1}/{cv['red_green_total']}",
                         "I" if flag == "I" else ("N" if cv["red_green_correct"] >= cv["red_green_total"] - 1 else "A")))
        rows.append(_row("Colour vision", "Pseudoisochromatic plates — blue-yellow", "both",
                         f"{cv['blue_yellow_correct']}/{cv['blue_yellow_total']}", "plates",
                         f"≥ 1/{cv['blue_yellow_total']}",
                         "I" if flag == "I" else ("N" if cv["blue_yellow_correct"] >= 1 else "A")))
    am = results.get("amsler") or {}
    for e in ("right", "left"):
        r = am.get(e)
        if r:
            abn = r["status"] == "abnormality_reported"
            rows.append(_row("Retina / macula", "Amsler grid (central 20°)", e,
                             "Abnormal: " + ", ".join(r["findings"]) if abn else "No distortion", "—",
                             "No distortion", "A" if abn else "N"))
    cs = results.get("contrast") or {}
    for e in ("both", "right", "left"):
        r = cs.get(e)
        if r:
            v = r["logcs"]
            flag = "A" if v is None or v < 1.5 else "B" if v < 1.65 else "N"
            rows.append(_row("Contrast", "Contrast sensitivity (Pelli-Robson method)", e,
                             "Not measurable" if v is None else f"{'≥ ' if r['ceiling_reached'] else ''}{v:.2f}",
                             "log CS", "≥ 1.65", flag))
    d = results.get("distance")
    if d and d.get("avg_distance_cm"):
        rows.append(_row("Ergonomics", "Mean screen viewing distance", "both", f"{d['avg_distance_cm']}", "cm",
                         f"≥ {d.get('min_allowed_cm', 50)}", "N" if d["avg_distance_cm"] >= d.get("min_allowed_cm", 50) else "B"))
    b = results.get("blink")
    if b and b.get("blink_rate_per_min") is not None:
        rows.append(_row("Ergonomics", "Blink rate during screen use", "both", f"{b['blink_rate_per_min']}", "/min",
                         "≥ 8 (screen work)", "N" if b["blink_rate_per_min"] >= 8 else "B"))
    return rows
