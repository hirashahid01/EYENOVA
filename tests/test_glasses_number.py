"""Glasses number check: engine, results, report and page flow."""

import json

import pytest

from models import glasses_number as gn
from models.lab import lab_rows
from models.report import build_report
from tests.test_app import _click, _ready


def acuity(logmar, distance=3.0, worse=False):
    return {"logmar": logmar, "snellen_metric": "6/x", "distance_m": distance, "worse_than_chart": worse}


def ideal_eye(power, distance=3.0):
    """Exact measurements of a short-sighted eye of ``power`` dioptres."""
    return acuity(gn.logmar_from_defocus(power - 1 / distance), distance), 100 / power


@pytest.mark.parametrize("power", [1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0])
@pytest.mark.parametrize("distance", [2.0, 3.0])
def test_ideal_eye_is_recovered(power, distance):
    a, far = ideal_eye(power, distance)
    r = gn.estimate("right", a, "measured", far)
    assert r["status"] == "estimate"
    assert r["number"] == pytest.approx(power, abs=0.13)
    assert r["low"] <= power <= r["high"] and r["high"] - r["low"] >= 1.0
    json.dumps(r)


def test_blur_model_inverts_and_rounds():
    for e in (0.0, 0.5, 2.0, 5.0):
        assert gn.defocus_from_logmar(gn.logmar_from_defocus(e)) == pytest.approx(e, abs=1e-6)
    assert gn.round_quarter(1.87) == 1.75 and gn.round_quarter(1.88) == 2.0
    assert gn.format_number(2.5) == "-2.50" and gn.format_number(0) == "0.00"


def test_no_number_unless_methods_agree():
    a, _ = ideal_eye(3.0)
    assert gn.estimate("left", a, "never")["status"] == "no_number"      # long sight, cataract, astigmatism...
    assert gn.estimate("left", a, "far")["status"] == "no_number"        # blurred far, but clear at 1 m
    assert gn.estimate("left", a, "measured", 90)["status"] == "no_number"
    assert gn.estimate("left", a, "measured", 90)["number"] is None


def test_clear_mild_and_very_high():
    clear = gn.estimate("right", acuity(0.0))
    assert clear["status"] == "clear" and "can still be missed" in clear["advice"]
    mild = gn.estimate("right", acuity(0.2), "far")
    assert mild["status"] == "estimate" and 0.5 <= mild["number"] <= 1.0
    assert mild["low"] == 0.0  # "no number at all" stays inside the range
    high = gn.estimate("right", acuity(1.4, worse=True), "measured", 10)
    assert high["number"] == 10 and "retina" in high["advice"]


def test_invalid_input_is_rejected():
    with pytest.raises(ValueError):
        gn.estimate("right", acuity(0.5))
    for cm in (None, 2, 400):
        with pytest.raises(ValueError):
            gn.estimate("right", acuity(0.5), "measured", cm)


def test_current_glasses_and_reading_add():
    assert [gn.check_current_glasses("right", acuity(v))["status"] for v in (0.0, 0.2, 0.6)] == [
        "glasses_ok", "glasses_weak", "glasses_poor"]
    assert gn.reading_add(None) is None and gn.reading_add(30) is None
    assert gn.reading_add(42) == 0.75 and gn.reading_add(70) == 2.5


def test_results_table_report_and_pdf():
    from utils.pdf_report import build_pdf

    a, far = ideal_eye(2.5)
    results = {"glasses_number": {
        "right": gn.estimate("right", a, "measured", far), "left": gn.estimate("left", a, "never"),
        "right_glasses": gn.check_current_glasses("right", acuity(0.0))}}
    rows = lab_rows(results)
    assert [r["flag"] for r in rows] == ["B", "I", "N"] and rows[0]["result"].startswith("-2.50 (")
    assert "not a prescription" in rows[0]["test"]
    (section,) = build_report(results)
    assert section["level"] == "prompt" and "Not a prescription" in section["limitations"]
    pdf = build_pdf({"id": "abcdef", "results": results}, None)
    assert pdf.startswith(b"%PDF")


def test_page_estimate_flow():
    """A virtual -2.50 eye answers letters from its blur, then measures 40 cm."""
    at = _ready("glasses_number")
    _click(at, "I'm 3 m away")
    limit = gn.logmar_from_defocus(2.5 - 1 / 3)
    while not at.session_state["gn_test"].finished:
        t = at.session_state["gn_test"]
        _click(at, t.current_direction.title() if t.current_logmar >= limit else "Not sure")
    assert any("find your clear point" in s.value for s in at.subheader)
    _click(at, "Show my result")
    assert any("Choose one answer" in e.value for e in at.error)
    at.radio(key="gn_clear_choice").set_value("measured").run()
    at.number_input(key="gn_far_cm").set_value(40).run()
    _click(at, "Show my result")
    r = at.session_state["results"]["glasses_number"]["right"]
    assert r["status"] == "estimate" and abs(r["number"] - 2.5) <= 0.5
    for page in ("results", "report", "analysis", "dashboard", "history"):
        at.switch_page(f"app_pages/{page}.py").run()
        assert not at.exception, at.exception


def test_page_current_glasses_flow():
    at = _ready("glasses_number")
    at.segmented_control(key="gn_mode").set_value("current").run()
    _click(at, "I'm 3 m away")
    while not at.session_state["gn_test"].finished:
        _click(at, at.session_state["gn_test"].current_direction.title())
    assert at.session_state["results"]["glasses_number"]["right_glasses"]["status"] == "glasses_ok"
