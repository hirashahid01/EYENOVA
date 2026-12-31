"""Approximate glasses number (spherical power) for short sight. An ESTIMATE, never a prescription.

Two independent measurements are made for each eye, without glasses:

1. Far letters. Blur makes the smallest readable letter bigger. For an eye whose far point is closer than the
   letters, ``MAR^2 = 1 + (k * p * E)^2`` with MAR = 10^logMAR in arc minutes, p = pupil diameter in mm,
   E = defocus in dioptres and k = 0.65 (after Smith, 1991). A 4 mm pupil is assumed because a web page cannot
   measure it. Letters at d metres are themselves in focus for a 1/d dioptre short-sighted eye, so
   ``number = E + 1/d``.
2. Clear point. A short-sighted eye sees sharply only up to its far point: ``number = 100 / far point in cm``.

A number is reported only when both agree. Everything else (blur at every distance, disagreement) is reported as
"no reliable number", because long sight, astigmatism, cataract or lazy eye also blur distance vision.

What this cannot do: plus numbers for distance (young eyes focus through them), cylinder and axis, prism, and
small minus numbers. Reading additions are only the typical value for an age, not a measurement.

Not clinically validated.
"""

from __future__ import annotations

import math

PUPIL_MM = 4.0
BLUR_K = 0.65
CLEAR_LOGMAR = 0.10          # 6/7.5: at or better than this, distance blur is not measurable here
LEVELS = [round(1.3 - 0.1 * i, 1) for i in range(14)]  # 1.3 .. 0.0
FAR_POINT_CM = (8, 100)      # range that can be entered
HIGH_NUMBER = 6.0            # high short sight: retinal checks advised
STEP = 0.25                  # lenses are made in quarter dioptres

# Typical (tentative) reading additions by age.
READING_ADD = ((40, 0.75), (45, 1.25), (50, 1.75), (55, 2.25), (60, 2.50))


def drawable_levels(distance_m: float, px_per_mm: float, max_px: float) -> list[float]:
    from models.visual_acuity import MIN_OPTOTYPE_PX, optotype_height_px

    return [lv for lv in LEVELS if MIN_OPTOTYPE_PX <= optotype_height_px(lv, distance_m, px_per_mm) <= max_px]


def defocus_from_logmar(logmar: float, pupil_mm: float = PUPIL_MM) -> float:
    """Dioptres of blur that explain an acuity (0 when acuity is 0.0 logMAR or better)."""
    return math.sqrt(max(10 ** (2 * logmar) - 1.0, 0.0)) / (BLUR_K * pupil_mm)


def logmar_from_defocus(dioptres: float, pupil_mm: float = PUPIL_MM) -> float:
    return 0.5 * math.log10(1.0 + (BLUR_K * pupil_mm * max(dioptres, 0.0)) ** 2)


def round_quarter(value: float) -> float:
    return math.floor(value / STEP + 0.5) * STEP


def format_number(magnitude: float) -> str:
    """Minus power as written on a prescription, e.g. ``-2.50``."""
    return "0.00" if magnitude < STEP / 2 else f"-{magnitude:.2f}"


def reading_add(age: int | None) -> float | None:
    """Typical reading addition for an age, or None below 40 / age unknown."""
    if age is None:
        return None
    add = None
    for start, value in READING_ADD:
        if age >= start:
            add = value
    return add


def needs_clear_point(acuity: dict) -> bool:
    return acuity["logmar"] > CLEAR_LOGMAR


def _base(eye: str, acuity: dict, status: str, **extra) -> dict:
    return {
        "eye": eye, "status": status, "logmar": acuity["logmar"], "snellen_metric": acuity["snellen_metric"],
        "distance_m": acuity["distance_m"], "with_glasses": False, "number": None, "low": None, "high": None,
        "far_point_cm": None, **extra,
    }


def _no_number(eye: str, acuity: dict, why: str, **extra) -> dict:
    return _base(
        eye, acuity, "no_number", summary=f"No reliable number. {why}",
        advice="Book an eye exam. Blur can come from astigmatism, long sight or an eye condition, not only short sight.",
        **extra)


def estimate(eye: str, acuity: dict, clear_point: str | None = None, far_point_cm: float | None = None) -> dict:
    """Combine both measurements for one eye tested WITHOUT glasses.

    ``acuity`` is a result dict of the letter test. ``clear_point`` is "measured" (with ``far_point_cm``),
    "far" (print still sharp at 1 metre) or "never" (blurry at every distance).
    """
    d = acuity["distance_m"]
    if not needs_clear_point(acuity):
        missed = math.ceil((1 / d + defocus_from_logmar(CLEAR_LOGMAR)) / STEP) * STEP
        return _base(
            eye, acuity, "clear", number=0.0,
            summary=f"No minus number found. Distance vision is clear ({acuity['snellen_metric']}).",
            advice=f"A small minus number (up to about -{missed:.2f}), a plus number or astigmatism can still be "
                   "missed. Have an eye exam if you get headaches or blur.")
    if clear_point is None:
        raise ValueError("The clear-point answer is needed when distance vision is blurred.")
    if clear_point == "never":
        return _no_number(eye, acuity, "Print was blurry at every distance, which simple short sight does not explain.")

    from_letters = defocus_from_logmar(acuity["logmar"]) + 1 / d
    if clear_point == "far":
        if from_letters > 1.75:
            return _no_number(eye, acuity, "Far letters were blurred, but print was sharp at 1 metre.")
        number, spread = min(from_letters, 1.0), 0.5
    else:
        if far_point_cm is None or not FAR_POINT_CM[0] <= far_point_cm <= FAR_POINT_CM[1]:
            raise ValueError(f"Enter a distance from {FAR_POINT_CM[0]} to {FAR_POINT_CM[1]} cm.")
        from_clear_point = 100.0 / far_point_cm
        extra = {"far_point_cm": far_point_cm}
        if acuity.get("worse_than_chart"):
            # The letters only give a lower limit here, so the clear point decides and the range is wide.
            if from_clear_point < 0.65 * from_letters:
                return _no_number(eye, acuity, "The two measurements do not match.", **extra)
            number, spread = from_clear_point, max(1.5, 0.2 * from_clear_point)
        else:
            mean = (from_letters + from_clear_point) / 2
            if abs(from_letters - from_clear_point) > max(1.0, 0.45 * mean):
                return _no_number(eye, acuity, "The two measurements do not match.", **extra)
            # Inverse-variance weighting: the letter method is uncertain by pupil size, the tape by depth of focus.
            sd_letters, sd_tape = 0.25 + 0.25 * from_letters, 0.35 + 0.08 * from_clear_point
            w1, w2 = sd_letters**-2, sd_tape**-2
            number = (w1 * from_letters + w2 * from_clear_point) / (w1 + w2)
            spread = max(0.5, 1.5 * (w1 + w2) ** -0.5, abs(from_letters - from_clear_point) / 2)

    number = max(round_quarter(number), STEP)
    spread = math.ceil(spread / STEP - 1e-9) * STEP
    low, high = max(number - spread, 0.0), number + spread
    if clear_point == "far":
        low = 0.0  # print was sharp at 1 metre, so having no minus number at all is still possible
    advice = "Do not order glasses from this. Take it to an optometrist, who will measure your exact number."
    if number >= HIGH_NUMBER:
        advice = "This is a high number. Book an eye exam with a retina check soon. " + advice
    return _base(
        eye, acuity, "estimate", number=number, low=low, high=high,
        far_point_cm=far_point_cm if clear_point == "measured" else None,
        summary=f"Approximate number {format_number(number)} "
                f"(likely between {format_number(low)} and {format_number(high)}). Suggests short sight.",
        advice=advice)


def check_current_glasses(eye: str, acuity: dict) -> dict:
    """Judge the glasses the user already has from distance acuity while wearing them."""
    lm = acuity["logmar"]
    if lm <= CLEAR_LOGMAR:
        status, summary = "glasses_ok", "Your glasses still give clear distance vision."
        advice = "No change needed for distance. Keep your routine eye exams."
    elif lm <= 0.3:
        status, summary = "glasses_weak", "Distance vision is slightly blurred with your glasses."
        advice = "Your number may have changed. Book a routine eye exam."
    else:
        status, summary = "glasses_poor", "Distance vision is clearly blurred with your glasses."
        advice = "Book an eye exam soon. A new number or an eye condition could be the cause."
    out = _base(eye, acuity, status, summary=f"{summary} ({acuity['snellen_metric']})", advice=advice)
    out["with_glasses"] = True
    return out


def result_key(eye: str, with_glasses: bool) -> str:
    return f"{eye}_glasses" if with_glasses else eye
