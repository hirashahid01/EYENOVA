"""Amsler grid screening: geometry and evaluation of self-reported findings.

The standard Amsler chart is a 20 x 20 grid of 5 mm squares (10 cm overall)
viewed at about 28-30 cm so that each square subtends 1 degree and the grid
covers the central 20 degrees of vision. When the calibrated screen is too
small for 5 mm squares, EyeNova shrinks the squares and computes the viewing
distance that keeps each square at 1 degree.
"""

from __future__ import annotations

from models.calibration import distance_for_square

GRID_SQUARES = 20
STANDARD_SQUARE_MM = 5.0
REGIONS = ("Upper left", "Upper right", "Lower left", "Lower right", "Centre")

QUESTIONS = {
    "sees_centre_dot": "Can you see the central dot clearly?",
    "sees_all_corners": "While looking at the dot, can you see all four corners and sides of the grid?",
    "wavy_lines": "Do any lines look wavy, bent or distorted?",
    "missing_areas": "Are any areas missing, or do any parts of the grid disappear?",
    "blurred_areas": "Are any areas blurred or fuzzy compared with the rest?",
    "dark_spots": "Do you see any dark, grey or shadowy patches?",
}
# Answer that is the "normal" response for each question.
NORMAL_ANSWER = {
    "sees_centre_dot": True,
    "sees_all_corners": True,
    "wavy_lines": False,
    "missing_areas": False,
    "blurred_areas": False,
    "dark_spots": False,
}


def grid_geometry(px_per_mm: float, max_width_px: float) -> dict:
    """Square size and recommended viewing distance for this screen."""
    square_mm = STANDARD_SQUARE_MM
    if GRID_SQUARES * square_mm * px_per_mm > max_width_px:
        square_mm = max_width_px / (GRID_SQUARES * px_per_mm)
    distance_mm = distance_for_square(square_mm, 1.0)
    return {
        "square_mm": round(square_mm, 2),
        "square_px": square_mm * px_per_mm,
        "grid_px": GRID_SQUARES * square_mm * px_per_mm,
        "distance_cm": round(distance_mm / 10.0, 1),
    }


def evaluate_eye(answers: dict[str, bool], regions: list[str] | None = None) -> dict:
    """Return findings for one eye from yes/no answers."""
    abnormal = [q for q, normal in NORMAL_ANSWER.items() if q in answers and answers[q] != normal]
    labels = {
        "sees_centre_dot": "central dot not clearly visible",
        "sees_all_corners": "parts of the grid edges not visible",
        "wavy_lines": "wavy or distorted lines",
        "missing_areas": "missing areas",
        "blurred_areas": "blurred areas",
        "dark_spots": "dark or shadowy patches",
    }
    findings = [labels[q] for q in abnormal]
    if findings:
        status = "abnormality_reported"
        summary = "You reported: " + ", ".join(findings) + "."
    else:
        status = "no_abnormality_reported"
        summary = "No distortion, missing areas, blur or dark patches were reported."
    return {
        "status": status,
        "summary": summary,
        "findings": findings,
        "regions": list(regions or []) if findings else [],
        "answers": dict(answers),
    }
