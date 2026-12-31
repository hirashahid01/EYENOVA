"""Astigmatism screening with a clock-dial (radial fan) chart.

A person with uncorrected astigmatism sees lines in one orientation sharper
and darker than the lines at right angles to them. The clock-dial chart shows
12 bundles of three parallel lines labelled 1-12 like a clock face. Lines at
opposite hours (e.g. 12 and 6) share the same orientation (meridian).

This screen can only flag a *possible* astigmatism. It does not and cannot
measure cylinder power or axis; that needs a professional refraction.
"""

from __future__ import annotations

HOURS = tuple(range(1, 13))


def hour_to_meridian(hour: int) -> int:
    """Orientation (degrees, 0-179) of the clock-hour line, 0 = horizontal (3-9)."""
    if hour not in HOURS:
        raise ValueError("hour must be 1-12")
    # 12 o'clock is vertical (90 deg); each hour is 30 deg clockwise.
    return int((90 - 30 * hour) % 180)


def meridian_label(deg: int) -> str:
    pairs = {90: "12-6", 60: "1-7", 30: "2-8", 0: "3-9", 150: "4-10", 120: "5-11"}
    return pairs[deg % 180]


def evaluate(all_equal: str, darker_hours: list[int]) -> dict:
    """Evaluate one eye.

    ``all_equal`` is ``"equal"``, ``"different"`` or ``"unsure"``.
    """
    if all_equal == "equal":
        return {
            "status": "no_difference_reported",
            "summary": "All lines appeared equally dark and sharp: no sign of astigmatism on this screen.",
            "meridians": [],
            "darker_hours": [],
        }
    if all_equal == "unsure":
        return {
            "status": "inconclusive",
            "summary": "You were not sure whether the lines differed. Repeat the test in good lighting, or ask an optometrist.",
            "meridians": [],
            "darker_hours": [],
        }
    hours = sorted(set(int(h) for h in darker_hours))
    meridians = sorted({hour_to_meridian(h) for h in hours})
    if not hours:
        return {
            "status": "inconclusive",
            "summary": "You reported a difference but did not mark which lines looked darker.",
            "meridians": [],
            "darker_hours": [],
        }
    if len(meridians) <= 2:
        labels = ", ".join(meridian_label(m) + " o'clock" for m in meridians)
        summary = (
            f"Lines along {labels} looked darker or sharper. This pattern can be a sign of astigmatism. "
            "An eye examination can confirm it and measure any correction needed."
        )
        status = "possible_astigmatism"
    else:
        summary = (
            "Several unrelated line directions looked darker. This is less typical of astigmatism and can be "
            "caused by screen or viewing conditions; an eye examination is the reliable way to check."
        )
        status = "irregular_pattern"
    return {"status": status, "summary": summary, "meridians": meridians, "darker_hours": hours}
