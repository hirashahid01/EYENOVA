"""Screen calibration and visual-angle geometry.

The user matches an on-screen rectangle to a physical ID-1 bank card
(85.60 mm wide). Because the rectangle is drawn in CSS pixels, the result is a
CSS-pixels-per-millimetre ratio, which is exactly the unit the browser uses to
draw every optotype afterwards. The ratio stays valid as long as the browser
zoom level and display scaling are not changed.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from config.settings import CARD_WIDTH_MM

MIN_CARD_PX = 120
MAX_CARD_PX = 1400


@dataclass(frozen=True)
class Calibration:
    """Result of the bank-card calibration."""

    card_width_px: float
    px_per_mm: float

    def to_dict(self) -> dict:
        return asdict(self)


def calibrate_from_card(card_width_px: float) -> Calibration:
    """Return the CSS px/mm ratio for a rectangle matched to a bank card.

    Raises ValueError for widths that cannot belong to a real display.
    """
    if not (MIN_CARD_PX <= card_width_px <= MAX_CARD_PX):
        raise ValueError(
            f"Card width {card_width_px}px is outside the plausible range "
            f"{MIN_CARD_PX}-{MAX_CARD_PX}px."
        )
    return Calibration(card_width_px=float(card_width_px), px_per_mm=card_width_px / CARD_WIDTH_MM)


def size_for_visual_angle_mm(angle_arcmin: float, distance_mm: float) -> float:
    """Physical size (mm) that subtends ``angle_arcmin`` at ``distance_mm``.

    Uses the exact relation s = 2 d tan(theta / 2).
    """
    if distance_mm <= 0:
        raise ValueError("distance must be positive")
    theta = math.radians(angle_arcmin / 60.0)
    return 2.0 * distance_mm * math.tan(theta / 2.0)


def visual_angle_arcmin(size_mm: float, distance_mm: float) -> float:
    """Inverse of :func:`size_for_visual_angle_mm`."""
    return math.degrees(2.0 * math.atan(size_mm / (2.0 * distance_mm))) * 60.0


def mm_to_px(mm: float, px_per_mm: float) -> float:
    return mm * px_per_mm


def distance_for_square(square_mm: float, degrees: float = 1.0) -> float:
    """Viewing distance (mm) at which a square of ``square_mm`` subtends ``degrees``.

    Used by the Amsler grid, where each 5 mm square should subtend 1 degree.
    """
    return square_mm / (2.0 * math.tan(math.radians(degrees) / 2.0))
