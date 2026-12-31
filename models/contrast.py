"""Contrast sensitivity screening (Pelli-Robson style).

Method
* Large letters (2.8 degrees high at 1 m, as on the Pelli-Robson chart) on a
  white background, in triplets whose Weber contrast falls by 0.15 log units
  per step, from log CS 0.00 (100 % contrast) to 2.25 (0.56 %).
* A triplet is passed when at least 2 of its 3 letters are named correctly;
  the score is the log CS of the last passed triplet (Pelli et al., 1988;
  Elliott et al., 1990 scoring rule).
* An 8-bit display cannot draw arbitrarily small contrasts. Each target
  contrast is converted to linear luminance, encoded to the nearest 8-bit sRGB
  value, and the contrast that is *actually* displayed is computed from that
  code. Levels that collapse onto the same grey value are merged, and the
  score always uses the achieved (not the nominal) contrast.

Letters come from the Sloan set (C D H K N O R S V Z) but are drawn in the
browser's bold sans-serif font, not the Sloan typeface.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from models.calibration import size_for_visual_angle_mm

SLOAN_LETTERS = ("C", "D", "H", "K", "N", "O", "R", "S", "V", "Z")
NOMINAL_LOGCS = [round(0.15 * i, 2) for i in range(16)]  # 0.00 .. 2.25
LETTERS_PER_LEVEL = 3
PASS_MARK = 2
LETTER_ANGLE_DEG = 2.8
VIEWING_DISTANCE_M = 1.0


def srgb_encode(lin: float) -> float:
    lin = min(max(lin, 0.0), 1.0)
    return 12.92 * lin if lin <= 0.0031308 else 1.055 * lin ** (1 / 2.4) - 0.055


def srgb_decode(v: float) -> float:
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def grey_for_contrast(weber_contrast: float) -> tuple[int, float]:
    """8-bit grey code on a white (255) background and the achieved Weber contrast."""
    target = 1.0 - weber_contrast
    code = int(round(srgb_encode(target) * 255))
    achieved = 1.0 - srgb_decode(code / 255.0)
    return code, achieved


def build_levels() -> list[dict]:
    """Displayable levels with nominal and achieved contrast; duplicates removed."""
    levels = []
    seen_codes = set()
    for lcs in NOMINAL_LOGCS:
        code, achieved = grey_for_contrast(10 ** (-lcs))
        if code >= 255 or code in seen_codes:
            continue
        seen_codes.add(code)
        levels.append(
            {
                "nominal_logcs": lcs,
                "grey": code,
                "achieved_contrast": achieved,
                "achieved_logcs": round(-math.log10(achieved), 2),
            }
        )
    return levels


def letter_height_mm(distance_m: float = VIEWING_DISTANCE_M) -> float:
    return size_for_visual_angle_mm(LETTER_ANGLE_DEG * 60.0, distance_m * 1000.0)


def classify_logcs(logcs: float) -> tuple[str, str]:
    """Plain-language bands commonly used with Pelli-Robson scores in adults."""
    if logcs >= 1.65:
        return "Within typical range", "Typical adult contrast sensitivity is around 1.65-1.95 log CS."
    if logcs >= 1.5:
        return "Borderline", "Slightly below the typical adult range."
    if logcs >= 1.0:
        return "Reduced", "Below the typical range; everyday tasks in dim light may be harder."
    return "Markedly reduced", "Well below the typical range."


@dataclass
class ContrastTest:
    eye: str
    variant: int | None = None
    seed: int = field(default_factory=lambda: random.SystemRandom().randint(0, 2**31))
    levels: list[dict] = field(default_factory=build_levels)
    level_index: int = 0
    letter_index: int = 0
    letters: list[list[str]] = field(default_factory=list)
    responses: list[dict] = field(default_factory=list)
    finished: bool = False

    def __post_init__(self) -> None:
        if self.variant is not None:
            self.seed = 6271 * (self.variant + 1)
        if not self.letters:
            rng = random.Random(self.seed)
            self.letters = [rng.sample(SLOAN_LETTERS, LETTERS_PER_LEVEL) for _ in self.levels]

    @property
    def current_level(self) -> dict:
        return self.levels[self.level_index]

    @property
    def current_letter(self) -> str:
        return self.letters[self.level_index][self.letter_index]

    @property
    def progress(self) -> float:
        if self.finished:
            return 1.0
        return (self.level_index * LETTERS_PER_LEVEL + self.letter_index) / (len(self.levels) * LETTERS_PER_LEVEL)

    def answer(self, response: str) -> None:
        if self.finished:
            return
        self.responses.append(
            {
                "level": self.level_index,
                "shown": self.current_letter,
                "response": response,
                "correct": response == self.current_letter,
            }
        )
        level_resp = [r for r in self.responses if r["level"] == self.level_index]
        wrong = sum(not r["correct"] for r in level_resp)
        if wrong > LETTERS_PER_LEVEL - PASS_MARK:
            self.finished = True
            return
        self.letter_index += 1
        if self.letter_index >= LETTERS_PER_LEVEL:
            self.letter_index = 0
            self.level_index += 1
            if self.level_index >= len(self.levels):
                self.level_index = len(self.levels) - 1
                self.finished = True

    def passed_levels(self) -> list[int]:
        passed = []
        for i in range(len(self.levels)):
            rs = [r for r in self.responses if r["level"] == i]
            if len(rs) >= PASS_MARK and sum(r["correct"] for r in rs) >= PASS_MARK:
                passed.append(i)
        return passed

    def result(self) -> dict:
        passed = self.passed_levels()
        if passed:
            last = self.levels[max(passed)]
            score = last["achieved_logcs"]
            # The first level is 100 % contrast; log10(1/1) = 0.
            score = max(score, 0.0)
            nominal = last["nominal_logcs"]
        else:
            score, nominal = None, None
        category, meaning = classify_logcs(score) if score is not None else (
            "Not measurable",
            "Even the full-contrast letters were not identified; check the test setup and seek an eye examination.",
        )
        max_level = self.levels[-1]
        return {
            "eye": self.eye,
            "question_set": None if self.variant is None else self.variant + 1,
            "logcs": score,
            "nominal_logcs": nominal,
            "category": category,
            "meaning": meaning,
            "ceiling_reached": bool(passed) and max(passed) == len(self.levels) - 1,
            "screen_limit_logcs": max_level["achieved_logcs"],
            "correct": sum(r["correct"] for r in self.responses),
            "presented": len(self.responses),
        }
