"""Unit tests for the screening calculations."""

import math

import pytest

from models import amsler, astigmatism, calibration, colour_vision, contrast, visual_acuity as va


# --- calibration -----------------------------------------------------------
def test_card_calibration_ratio():
    cal = calibration.calibrate_from_card(323.5)
    assert cal.px_per_mm == pytest.approx(323.5 / 85.6)


@pytest.mark.parametrize("bad", [0, 50, 5000])
def test_card_calibration_rejects_implausible(bad):
    with pytest.raises(ValueError):
        calibration.calibrate_from_card(bad)


def test_visual_angle_roundtrip():
    s = calibration.size_for_visual_angle_mm(5, 6000)
    assert s == pytest.approx(8.727, abs=0.002)  # classic 6/6 letter at 6 m = 8.73 mm
    assert calibration.visual_angle_arcmin(s, 6000) == pytest.approx(5.0)


def test_amsler_square_distance():
    # 5 mm square subtends 1 degree at ~28.6 cm
    assert calibration.distance_for_square(5.0) == pytest.approx(286.5, abs=0.2)


# --- visual acuity -----------------------------------------------------------
def test_optotype_sizes():
    assert va.optotype_height_mm(0.0, 3.0) == pytest.approx(4.363, abs=0.002)
    assert va.optotype_height_mm(1.0, 3.0) == pytest.approx(43.63, abs=0.02)


def test_snellen_conversions():
    assert va.snellen_metric(0.0) == "6/6"
    assert va.snellen_metric(0.3) == "6/12"
    assert va.snellen_imperial(1.0) == "20/200"
    assert va.decimal_acuity(0.0) == 1.0


def test_measurable_levels_excludes_tiny_optotypes():
    levels = va.measurable_levels(4.0, 2.0)  # low-res screen, far away
    for lm in levels:
        assert va.optotype_height_px(lm, 4.0, 2.0) >= va.MIN_OPTOTYPE_PX
    assert -0.1 not in levels


def _run(test, correct_until_logmar=None, wrong_pattern=None):
    """Answer correctly for lines >= correct_until_logmar, wrong below."""
    while not test.finished:
        lm = test.current_logmar
        right = correct_until_logmar is None or lm >= correct_until_logmar - 1e-9
        test.answer(test.current_direction if right else "unsure")
    return test.result()


def test_perfect_reader_scores_smallest_line():
    t = va.AcuityTest("right", 3.0, 4.0, "No correction", va.LOGMAR_LEVELS, seed=1)
    r = _run(t)
    assert r["logmar"] == pytest.approx(-0.1)
    assert r["ceiling_reached"]
    assert r["correct"] == 60


def test_letter_by_letter_score_stops_at_failed_line():
    t = va.AcuityTest("left", 3.0, 4.0, "Glasses", va.LOGMAR_LEVELS, seed=2)
    r = _run(t, correct_until_logmar=0.3)
    # Lines 1.0..0.3 (8 lines = 40 correct) read, then 0.2 failed after 3 wrong.
    assert r["correct"] == 40
    assert r["logmar"] == pytest.approx(1.0 + 0.1 - 0.02 * 40)  # = 0.30
    assert r["snellen_metric"] == "6/12"
    assert not r["ceiling_reached"]
    assert r["correction"] == "Glasses"


def test_failing_first_line_is_flagged():
    t = va.AcuityTest("right", 3.0, 4.0, "No correction", va.LOGMAR_LEVELS, seed=3)
    r = _run(t, correct_until_logmar=9)
    assert r["worse_than_chart"]
    assert r["logmar"] == pytest.approx(1.1)
    assert r["snellen_metric"] == "< 6/60" and r["snellen_imperial"] == "< 20/200"


def test_orientations_no_immediate_repeat():
    t = va.AcuityTest("right", 3.0, 4.0, "x", va.LOGMAR_LEVELS, seed=7)
    for line in t.orientations:
        assert all(a != b for a, b in zip(line, line[1:]))


def test_interocular_flag():
    assert va.interocular_difference_flag({"logmar": 0.0}, {"logmar": 0.2})
    assert not va.interocular_difference_flag({"logmar": 0.0}, {"logmar": 0.1})


def test_who_categories():
    assert va.classify_logmar(-0.1)[0] == "Within typical range"
    assert va.classify_logmar(0.4)[0] == "Mild visual impairment range"
    assert va.classify_logmar(1.2)[0] == "Severe visual impairment range"


# --- colour vision -------------------------------------------------------------
def test_plate_colours_are_confusion_pairs():
    from utils.plates import simulated_difference

    for kind in ("protan", "deutan"):
        normal, simulated = simulated_difference(kind)
        assert normal > 0.3  # clearly visible to a trichromat
        assert simulated < 1e-4  # invisible to the simulated dichromat
    normal, simulated = simulated_difference("tritan")
    assert simulated < normal * 0.2


def test_plate_rendering_shape_and_determinism():
    from utils.plates import generate_plate

    a = generate_plate("12", "control", 5, size=200)
    b = generate_plate("12", "control", 5, size=200)
    assert a.shape == (200, 200, 3)
    assert (a == b).all()


def test_colour_all_correct():
    res = colour_vision.evaluate({p.plate_id: p.answer for p in colour_vision.PLATES})
    assert res["status"] == "no_difficulty_detected"
    assert res["red_green_correct"] == 4


def test_colour_red_green_difficulty():
    resp = {p.plate_id: p.answer for p in colour_vision.PLATES}
    for p in colour_vision.PLATES:
        if p.kind == "deutan":
            resp[p.plate_id] = colour_vision.NO_NUMBER
    res = colour_vision.evaluate(resp)
    assert res["status"] == "possible_difficulty"
    assert "red-green" in res["summary"] and "deutan" in res["summary"]


def test_colour_invalid_when_control_missed():
    resp = {p.plate_id: p.answer for p in colour_vision.PLATES}
    resp[1] = "17"
    assert colour_vision.evaluate(resp)["status"] == "invalid"


def test_plate_options_contain_answer():
    for p in colour_vision.PLATES:
        assert p.answer in p.options and len(set(p.options)) == len(p.options)


# --- amsler ------------------------------------------------------------------
def test_amsler_normal_and_abnormal():
    normal = dict(amsler.NORMAL_ANSWER)
    assert amsler.evaluate_eye(normal)["status"] == "no_abnormality_reported"
    abn = dict(normal, wavy_lines=True)
    r = amsler.evaluate_eye(abn, ["Centre"])
    assert r["status"] == "abnormality_reported"
    assert "wavy" in r["summary"] and r["regions"] == ["Centre"]


def test_amsler_geometry_shrinks_on_small_screen():
    g = amsler.grid_geometry(6.0, 320)
    assert g["grid_px"] == pytest.approx(320)
    assert g["distance_cm"] < 28.7
    g2 = amsler.grid_geometry(3.78, 680)
    assert g2["square_mm"] == 5.0 and g2["distance_cm"] == pytest.approx(28.6, abs=0.1)


# --- astigmatism ----------------------------------------------------------------
def test_hour_to_meridian():
    assert astigmatism.hour_to_meridian(12) == 90
    assert astigmatism.hour_to_meridian(6) == 90
    assert astigmatism.hour_to_meridian(3) == 0
    assert astigmatism.hour_to_meridian(1) == 60


def test_astigmatism_outcomes():
    assert astigmatism.evaluate("equal", [])["status"] == "no_difference_reported"
    r = astigmatism.evaluate("different", [12, 6])
    assert r["status"] == "possible_astigmatism" and r["meridians"] == [90]
    assert astigmatism.evaluate("different", [1, 3, 5])["status"] == "irregular_pattern"
    assert astigmatism.evaluate("different", [])["status"] == "inconclusive"


# --- contrast ---------------------------------------------------------------------
def test_contrast_quantisation():
    code, achieved = contrast.grey_for_contrast(1.0)
    assert code == 0 and achieved == pytest.approx(1.0)
    levels = contrast.build_levels()
    greys = [lv["grey"] for lv in levels]
    assert len(greys) == len(set(greys))  # no duplicate displayed levels
    assert all(lv["grey"] < 255 for lv in levels)
    # achieved contrast is close to the nominal one for mid levels
    mid = next(lv for lv in levels if lv["nominal_logcs"] == 0.9)
    assert mid["achieved_logcs"] == pytest.approx(0.9, abs=0.03)


def test_contrast_letters_fade_despite_test_screen_css():
    """styles.css forces black text on test screens; each letter's grey must override it."""
    from components.graphics import contrast_letter

    greys = [lv["grey"] for lv in contrast.build_levels()]
    assert greys == sorted(greys) and greys[0] == 0 and greys[-1] > 240
    for g in greys:
        assert f"color:rgb({g},{g},{g}) !important" in contrast_letter("K", g, 100)


def test_contrast_letter_size():
    assert contrast.letter_height_mm(1.0) == pytest.approx(48.9, abs=0.1)


def test_contrast_scoring_two_of_three():
    t = contrast.ContrastTest("both", seed=4)
    stop_level = 5
    while not t.finished:
        ok = t.level_index < stop_level
        t.answer(t.current_letter if ok else "Can't see")
    r = t.result()
    assert r["logcs"] == t.levels[stop_level - 1]["achieved_logcs"]
    assert not r["ceiling_reached"]


def test_contrast_not_measurable():
    t = contrast.ContrastTest("right", seed=1)
    while not t.finished:
        t.answer("Can't see")
    assert t.result()["logcs"] is None


def test_contrast_ceiling():
    t = contrast.ContrastTest("left", seed=9)
    while not t.finished:
        t.answer(t.current_letter)
    r = t.result()
    assert r["ceiling_reached"] and math.isclose(r["logcs"], t.levels[-1]["achieved_logcs"])
