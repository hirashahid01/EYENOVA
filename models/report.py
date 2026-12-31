"""Turn raw test results into an explained screening report.

Deliberately, no overall "eye health score" is produced: each test is reported
on its own with what was tested, what the result indicates, its limitations
and a suggested next step.
"""

from __future__ import annotations

from models.visual_acuity import interocular_difference_flag

LEVEL_OK = "ok"
LEVEL_ATTENTION = "attention"
LEVEL_PROMPT = "prompt"  # see a professional soon
LEVEL_INFO = "info"


EYE_NAMES = {"right": "Right eye", "left": "Left eye", "both": "Both eyes"}


def _acuity_section(va: dict) -> dict:
    from models.visual_acuity import pinhole_interpretation

    eyes = {e: va.get(e) for e in ("right", "left")}
    lines = []
    level = LEVEL_OK
    for key in ("right", "left", "both", "right_pinhole", "left_pinhole"):
        r = va.get(key)
        if not r:
            continue
        r = {"eye": key.replace("_pinhole", ""), "pinhole": key.endswith("_pinhole"), **r}  # older sessions lack these
        prefix = "≤ " if r.get("ceiling_reached") else ""
        worse = " (could not read the largest line)" if r.get("worse_than_chart") else ""
        tag = " with pinhole" if r.get("pinhole") else ""
        lines.append(
            f"{EYE_NAMES[r['eye']]}{tag}: {prefix}{r['logmar']:.2f} logMAR ({r['snellen_metric']}, {r['snellen_imperial']}) "
            f"— {r['category']}{worse}."
        )
        if r.get("pinhole"):
            msg = pinhole_interpretation(va.get(r["eye"]), r)
            if msg:
                lines.append(msg)
            continue
        if r["logmar"] > 0.3 or r.get("worse_than_chart"):
            level = LEVEL_PROMPT
        elif r["logmar"] > 0.0 and level == LEVEL_OK:
            level = LEVEL_ATTENTION
    if interocular_difference_flag(eyes["right"], eyes["left"]):
        lines.append("The two eyes differ by two lines or more. Get this checked.")
        level = LEVEL_PROMPT
    next_step = {
        LEVEL_OK: "No action needed. Keep routine eye exams every 2 years.",
        LEVEL_ATTENTION: "Book a routine eye exam. Glasses may help.",
        LEVEL_PROMPT: "Book an eye exam soon.",
    }[level]
    any_eye = next((r for r in va.values() if r), {})
    return {
        "title": "Visual acuity",
        "tested": f"Distance vision on an E chart ({any_eye.get('distance_m', '?')} m, {any_eye.get('correction', '—')}).",
        "result": " ".join(lines),
        "limitations": "Depends on calibration, distance and lighting. Cannot give a glasses prescription.",
        "next_step": next_step,
        "level": level,
    }


def _near_section(nv: dict) -> dict:
    lines, level = [], LEVEL_OK
    for e in ("both", "right", "left"):
        r = nv.get(e)
        if not r:
            continue
        val = f"N{r['n_size']}" if r["n_size"] else "not measurable"
        lines.append(f"{EYE_NAMES[e]}: {val} at {r['distance_cm']} cm ({r['correction']}) — {r['category']}.")
        if r["n_size"] is None or r["n_size"] > 12:
            level = LEVEL_PROMPT
        elif r["n_size"] > 6 and level == LEVEL_OK:
            level = LEVEL_ATTENTION
    return {
        "title": "Near vision",
        "tested": "Smallest print you can read at 40 cm.",
        "result": " ".join(lines),
        "limitations": "Distance and reading ease are judged by you.",
        "next_step": (
            "Reading glasses may help. An eye exam can confirm."
            if level != LEVEL_OK else "No action needed."
        ),
        "level": level,
    }


def _colour_section(cv: dict) -> dict:
    level = {"invalid": LEVEL_INFO, "possible_difficulty": LEVEL_ATTENTION}.get(cv["status"], LEVEL_OK)
    return {
        "title": "Colour vision",
        "tested": "Reading numbers hidden in coloured dots "
        f"(red-green {cv['red_green_correct']}/{cv['red_green_total']}, "
        f"blue-yellow {cv['blue_yellow_correct']}/{cv['blue_yellow_total']}).",
        "result": cv["summary"],
        "limitations": "Screen colours and night-mode filters affect the result.",
        "next_step": (
            "An optometrist can confirm with a clinical colour test."
            if level == LEVEL_ATTENTION
            else "Turn off screen filters and try again." if level == LEVEL_INFO else "No action needed."
        ),
        "level": level,
    }


def _amsler_section(am: dict) -> dict:
    lines, level = [], LEVEL_OK
    for eye in ("right", "left"):
        r = am.get(eye)
        if not r:
            continue
        where = f" Areas: {', '.join(r['regions'])}." if r.get("regions") else ""
        lines.append(f"{eye.title()} eye: {r['summary']}{where}")
        if r["status"] == "abnormality_reported":
            level = LEVEL_PROMPT
    return {
        "title": "Amsler grid",
        "tested": "The centre of your vision, each eye, for wavy lines or gaps.",
        "result": " ".join(lines),
        "limitations": "Based on what you report. Small changes can be missed.",
        "next_step": (
            "See an eye doctor within days. If it is sudden, get urgent care today."
            if level == LEVEL_PROMPT
            else "No action needed."
        ),
        "level": level,
    }


def _astig_section(ast: dict) -> dict:
    lines, level = [], LEVEL_OK
    for eye in ("right", "left"):
        r = ast.get(eye)
        if not r:
            continue
        lines.append(f"{eye.title()} eye: {r['summary']}")
        if r["status"] in ("possible_astigmatism", "irregular_pattern"):
            level = LEVEL_ATTENTION
        elif r["status"] == "inconclusive" and level == LEVEL_OK:
            level = LEVEL_INFO
    return {
        "title": "Astigmatism",
        "tested": "Whether some lines on a clock chart look darker.",
        "result": " ".join(lines),
        "limitations": "A sign only. It cannot measure astigmatism power.",
        "next_step": (
            "An eye exam can confirm it."
            if level == LEVEL_ATTENTION
            else "No action needed."
        ),
        "level": level,
    }


def _contrast_section(cs: dict) -> dict:
    lines, level = [], LEVEL_OK
    for eye in ("both", "right", "left"):
        r = cs.get(eye)
        if not r:
            continue
        value = "not measurable" if r["logcs"] is None else f"{'≥ ' if r['ceiling_reached'] else ''}{r['logcs']:.2f} log CS"
        lines.append(f"{'Both eyes' if eye == 'both' else eye.title() + ' eye'}: {value} — {r['category']}.")
        if r["logcs"] is None or r["logcs"] < 1.5:
            level = LEVEL_PROMPT if (r["logcs"] is None or r["logcs"] < 1.0) else LEVEL_ATTENTION
        elif r["logcs"] < 1.65 and level == LEVEL_OK:
            level = LEVEL_ATTENTION
    return {
        "title": "Contrast sensitivity",
        "tested": "The faintest grey letters you can read.",
        "result": " ".join(lines),
        "limitations": "Screen brightness and glare affect the result.",
        "next_step": (
            "Low contrast vision can have medical causes. Book an eye exam."
            if level != LEVEL_OK
            else "No action needed."
        ),
        "level": level,
    }


def _glasses_section(gn: dict) -> dict:
    from models.glasses_number import HIGH_NUMBER

    lines, advice, level = [], [], LEVEL_OK
    for key in ("right", "left", "right_glasses", "left_glasses"):
        r = gn.get(key)
        if not r:
            continue
        lines.append(f"{EYE_NAMES[r['eye']]}{' with glasses' if r['with_glasses'] else ''}: {r['summary']}")
        if r["advice"] not in advice:
            advice.append(r["advice"])
        if r["status"] in ("no_number", "glasses_poor") or (r["number"] or 0) >= HIGH_NUMBER:
            level = LEVEL_PROMPT
        elif r["status"] in ("estimate", "glasses_weak") and level == LEVEL_OK:
            level = LEVEL_ATTENTION
    return {
        "title": "Glasses number check",
        "tested": "How blurred far letters are, and how far away print stays sharp.",
        "result": " ".join(lines),
        "limitations": "A rough estimate for short sight only. Not a prescription. Plus numbers, cylinder and axis are not measured.",
        "next_step": " ".join(advice),
        "level": level,
    }


SECTION_BUILDERS = {
    "visual_acuity": _acuity_section,
    "near_vision": _near_section,
    "colour_vision": _colour_section,
    "amsler": _amsler_section,
    "astigmatism": _astig_section,
    "contrast": _contrast_section,
    "glasses_number": _glasses_section,
}


def build_report(results: dict) -> list[dict]:
    """Explained sections for every screening test present in ``results``."""
    sections = []
    for key, builder in SECTION_BUILDERS.items():
        if results.get(key):
            section = builder(results[key])
            section["key"] = key
            sections.append(section)
    return sections


def overall_summary(sections: list[dict]) -> tuple[str, str]:
    """A qualitative recommendation (not a score) derived from the sections."""
    if not sections:
        return LEVEL_INFO, "No tests done yet."
    levels = {s["level"] for s in sections}
    flagged = [s["title"] for s in sections if s["level"] in (LEVEL_PROMPT, LEVEL_ATTENTION)]
    if LEVEL_PROMPT in levels:
        return LEVEL_PROMPT, (
            f"Book an eye exam soon. Check: {', '.join(flagged)}."
        )
    if LEVEL_ATTENTION in levels:
        return LEVEL_ATTENTION, (
            f"Mention these at your next eye exam: {', '.join(flagged)}."
        )
    return LEVEL_OK, (
        "No concerns found. Keep your routine eye exams."
    )
