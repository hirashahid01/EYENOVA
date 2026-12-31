"""Tumbling-E visual acuity screening engine.

Method (documented so it can be checked):

* Optotype size follows the standard definition: a 0.0 logMAR (6/6, 20/20)
  optotype subtends 5 minutes of arc, its stroke width 1 minute of arc. A line
  of logMAR ``L`` is ``10 ** L`` times that size.
* Lines run from 1.0 logMAR (6/60) down to -0.1 logMAR (6/4.8) in 0.1 log steps
  with five optotypes per line, as on ETDRS-style charts.
* Scoring is letter-by-letter (ETDRS convention): every correct optotype is
  worth 0.02 logMAR, so ``logMAR = L_top + 0.1 - 0.02 * correct``.
* A line is failed when three of its five optotypes are wrong; the test stops
  there (remaining optotypes on that line count as not seen).
* Lines too small for the screen to draw faithfully (E height below
  ``MIN_OPTOTYPE_PX`` CSS pixels) are excluded and the result is reported as a
  "better than or equal to" ceiling when the user passes the smallest line.

References: Ferris et al., Am J Ophthalmol 1982 (ETDRS chart); ISO 8596;
WHO ICD-11 visual impairment categories.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from models.calibration import mm_to_px, size_for_visual_angle_mm

LOGMAR_LEVELS: list[float] = [round(1.0 - 0.1 * i, 1) for i in range(12)]  # 1.0 .. -0.1
OPTOTYPES_PER_LINE = 5
FAILS_TO_STOP = 3
LETTER_VALUE = 0.02
MIN_OPTOTYPE_PX = 10.0  # 5 strokes of >= 2 CSS px
DIRECTIONS = ("up", "right", "down", "left")
ROTATION_DEG = {"right": 0, "down": 90, "left": 180, "up": 270}


def optotype_height_mm(logmar: float, distance_m: float) -> float:
    """Height of a Tumbling E for ``logmar`` viewed at ``distance_m``."""
    return size_for_visual_angle_mm(5.0 * 10**logmar, distance_m * 1000.0)


def optotype_height_px(logmar: float, distance_m: float, px_per_mm: float) -> float:
    return mm_to_px(optotype_height_mm(logmar, distance_m), px_per_mm)


def measurable_levels(
    distance_m: float, px_per_mm: float, max_px: float | None = None
) -> list[float]:
    """logMAR lines the calibrated screen can draw at this distance."""
    levels = []
    for lm in LOGMAR_LEVELS:
        h = optotype_height_px(lm, distance_m, px_per_mm)
        if h < MIN_OPTOTYPE_PX:
            continue
        if max_px is not None and h > max_px:
            continue
        levels.append(lm)
    return levels


def snellen_metric(logmar: float) -> str:
    """6/x notation for a logMAR value."""
    d = 6 * 10**logmar
    return f"6/{d:.0f}" if d >= 10 else f"6/{d:.1f}".replace(".0", "")


def snellen_imperial(logmar: float) -> str:
    return f"20/{round(20 * 10**logmar)}"


def decimal_acuity(logmar: float) -> float:
    return round(10 ** (-logmar), 2)


def classify_logmar(logmar: float) -> tuple[str, str]:
    """Return (category, plain-language meaning) using WHO ICD-11 cut-offs.

    These describe the measured screening value only; they are not a diagnosis.
    """
    if logmar <= 0.0:
        return "Within typical range", "You read the 6/6 (20/20) line or smaller."
    if logmar <= 0.3:
        return (
            "Mildly reduced",
            "Slightly below 6/6. An eye test may help.",
        )
    if logmar <= 0.48:
        return "Mild visual impairment range", "Worse than 6/12 (20/40)."
    if logmar <= 1.0:
        return "Moderate visual impairment range", "Worse than 6/18 (20/60)."
    return "Severe visual impairment range", "Worse than 6/60 (20/200)."


@dataclass
class AcuityTest:
    """State machine for one eye's acuity test; safe to keep in session state."""

    eye: str
    distance_m: float
    px_per_mm: float
    correction: str
    levels: list[float]
    presentation: str = "line"  # "line" = crowded ETDRS line, "single" = isolated optotype
    pinhole: bool = False
    variant: int | None = None  # rotating question set (0-24); fixes the optotype sequence
    seed: int = field(default_factory=lambda: random.SystemRandom().randint(0, 2**31))
    line_index: int = 0
    letter_index: int = 0
    orientations: list[list[str]] = field(default_factory=list)
    responses: list[dict] = field(default_factory=list)
    finished: bool = False

    def __post_init__(self) -> None:
        if self.variant is not None:
            self.seed = 7919 * (self.variant + 1) + (0 if not self.pinhole else 104729)
        if not self.levels:
            raise ValueError("No measurable acuity lines for this screen and distance.")
        if not self.orientations:
            rng = random.Random(self.seed)
            lines = []
            for _ in self.levels:
                line: list[str] = []
                for _ in range(OPTOTYPES_PER_LINE):
                    choices = [d for d in DIRECTIONS if not line or d != line[-1]]
                    line.append(rng.choice(choices))
                lines.append(line)
            self.orientations = lines

    # -- current stimulus ------------------------------------------------
    @property
    def current_logmar(self) -> float:
        return self.levels[self.line_index]

    @property
    def current_direction(self) -> str:
        return self.orientations[self.line_index][self.letter_index]

    def current_height_px(self) -> float:
        return optotype_height_px(self.current_logmar, self.distance_m, self.px_per_mm)

    @property
    def progress(self) -> float:
        total = len(self.levels) * OPTOTYPES_PER_LINE
        done = self.line_index * OPTOTYPES_PER_LINE + self.letter_index
        return 1.0 if self.finished else min(done / total, 1.0)

    # -- answering --------------------------------------------------------
    def _line_responses(self, line_index: int) -> list[dict]:
        return [r for r in self.responses if r["line"] == line_index]

    def answer(self, response: str) -> None:
        """Record a response ('up'/'right'/'down'/'left' or 'unsure')."""
        if self.finished:
            return
        correct = response == self.current_direction
        self.responses.append(
            {
                "line": self.line_index,
                "logmar": self.current_logmar,
                "shown": self.current_direction,
                "response": response,
                "correct": correct,
            }
        )
        line = self._line_responses(self.line_index)
        wrong = sum(not r["correct"] for r in line)
        if wrong >= FAILS_TO_STOP:
            self.finished = True
            return
        self.letter_index += 1
        if self.letter_index >= OPTOTYPES_PER_LINE:
            self.letter_index = 0
            self.line_index += 1
            if self.line_index >= len(self.levels):
                self.line_index = len(self.levels) - 1
                self.letter_index = OPTOTYPES_PER_LINE - 1
                self.finished = True

    def undo(self) -> bool:
        """Remove the last answer and return to that optotype (Previous control)."""
        if not self.responses:
            return False
        last = self.responses.pop()
        self.line_index = last["line"]
        self.letter_index = sum(1 for r in self.responses if r["line"] == last["line"])
        self.finished = False
        return True

    # -- scoring --------------------------------------------------------------
    @property
    def total_correct(self) -> int:
        return sum(r["correct"] for r in self.responses)

    def logmar_score(self) -> float:
        """Letter-by-letter logMAR; bounded by the chart's smallest line."""
        top = self.levels[0]
        score = top + 0.1 - LETTER_VALUE * self.total_correct
        # A user who reads every optotype scores exactly the smallest line.
        return round(max(score, self.levels[-1]), 2)

    def result(self) -> dict:
        lm = self.logmar_score()
        all_read = self.total_correct == len(self.levels) * OPTOTYPES_PER_LINE
        # The test only ends on the first line if that line was failed.
        failed_top = self.finished and self.line_index == 0 and not all_read
        category, meaning = classify_logmar(lm)
        # Consistency check: wrong answers on lines >= 0.3 logMAR larger than the final score are unexpected.
        inconsistent = sum(1 for r in self.responses if not r["correct"] and r["logmar"] >= lm + 0.3 - 1e-9)
        return {
            "inconsistent_misses": inconsistent,
            "eye": self.eye,
            "pinhole": self.pinhole,
            "question_set": None if self.variant is None else self.variant + 1,
            "presentation": self.presentation,
            "logmar": lm,
            "snellen_metric": f"< {snellen_metric(self.levels[0])}" if failed_top else snellen_metric(lm),
            "snellen_imperial": f"< {snellen_imperial(self.levels[0])}" if failed_top else snellen_imperial(lm),
            "decimal": decimal_acuity(lm),
            "category": category,
            "meaning": meaning,
            "correct": self.total_correct,
            "presented": len(self.responses),
            "distance_m": self.distance_m,
            "correction": self.correction,
            "ceiling_reached": all_read,
            "worse_than_chart": failed_top,
            "smallest_line": self.levels[-1],
            "largest_line": self.levels[0],
        }


def result_key(eye: str, pinhole: bool) -> str:
    """Key under which a result is stored: 'right', 'left', 'both', or '<eye>_pinhole'."""
    return f"{eye}_pinhole" if pinhole else eye


def pinhole_interpretation(unaided: dict | None, pinhole: dict | None) -> str | None:
    """Clinical pinhole rule: an improvement of 2+ lines points to a refractive cause."""
    if not unaided or not pinhole:
        return None
    gain = round(unaided["logmar"] - pinhole["logmar"], 2)
    if gain >= 0.2:
        return f"Improved {gain / 0.1:.0f} lines with pinhole: likely a refractive (focus) problem. Glasses usually help."
    if unaided["logmar"] > 0.2:
        return "Vision did not improve with pinhole. See an eye doctor to check other causes."
    return "Little change with pinhole. Vision is already good."


def interocular_difference_flag(right: dict | None, left: dict | None) -> bool:
    """True when the eyes differ by 2 or more lines (0.2 logMAR)."""
    if not right or not left:
        return False
    return math.isclose(abs(right["logmar"] - left["logmar"]), 0.2) or abs(
        right["logmar"] - left["logmar"]
    ) > 0.2
