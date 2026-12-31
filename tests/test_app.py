"""Headless UI tests with Streamlit's AppTest (no browser needed)."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = [
    "home", "about", "login", "register", "dashboard", "instructions", "calibration", "visual_acuity",
    "colour_vision", "amsler", "astigmatism", "contrast", "distance", "blink", "results", "history",
    "privacy", "disclaimer", "patient", "near_vision", "faq", "analysis", "report", "contact", "profile",
    "recover", "not_found", "records", "validation", "admin", "ai_lab", "glasses_number", "system_check", "child_myopia", "assistant", "project",
]


def _app(timeout: float = 60) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=timeout)
    at.run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_without_exceptions(page):
    at = _app()
    at.switch_page(f"app_pages/{page}.py").run()
    assert not at.exception, at.exception


def test_test_pages_require_disclaimer_then_calibration():
    at = _app()
    at.switch_page("app_pages/visual_acuity.py").run()
    assert any("Before you start" in s.value for s in at.subheader)
    at.session_state["disclaimer_ack"] = True
    at.run()
    assert any(s.value == "Calibrate your screen first" for s in at.subheader)
    assert not any(b.label.startswith("I'm 3 m away") for b in at.button)
    # "Skip" uses an approximate standard size and unlocks the test.
    at.button(key="cal_gate_skip").click().run()
    assert not at.exception, at.exception
    assert at.session_state["calibration"]["approximate"] is True
    assert any(b.label.startswith("I'm 3 m away") for b in at.button)


def test_one_click_disclaimer():
    at = _app()
    at.switch_page("app_pages/colour_vision.py").run()
    at.button(key="disclaimer_accept").click().run()
    assert not at.exception, at.exception
    assert at.session_state["disclaimer_ack"] is True
    assert any(b.label == "Start colour vision test" for b in at.button)


def test_home_buttons_present():
    at = _app()
    labels = {b.label for b in at.button}
    assert {"Start Eye Test", "Learn More", "Read More"} <= labels
    assert [b.label for b in at.button].count("Start") == 7  # 4 core + 3 more tests


def _ready(page: str) -> AppTest:
    at = _app()
    at.session_state["disclaimer_ack"] = True
    at.session_state["calibration"] = {"card_width_px": 342.4, "px_per_mm": 4.0}
    at.switch_page(f"app_pages/{page}.py").run()
    assert not at.exception, at.exception
    return at


def _click(at: AppTest, label: str) -> AppTest:
    exact = [b for b in at.button if b.label == label]
    btn = exact[0] if exact else next(b for b in at.button if b.label.startswith(label))
    btn.click().run()
    assert not at.exception, at.exception
    return at


def test_visual_acuity_flow_records_result():
    at = _ready("visual_acuity")
    _click(at, "I'm 3 m away")
    test = at.session_state["va_test"]
    # Answer correctly for every optotype.
    while not test.finished:
        _click(at, test.current_direction.title())
        test = at.session_state["va_test"]
    res = at.session_state["results"]["visual_acuity"]["right"]
    assert res["logmar"] == pytest.approx(-0.1)
    assert any("right eye result" in s.value.lower() for s in at.subheader)


def test_colour_flow_records_result():
    from database import db
    from models.colour_vision import plate_set

    at = _ready("colour_vision")
    _click(at, "Start colour vision test")
    for plate in plate_set(at.session_state["cv_variant"]):
        _click(at, plate.answer)
    res = at.session_state["results"]["colour_vision"]
    assert res["status"] == "no_difficulty_detected" and 1 <= res["question_set"] <= 25
    # A patient record was created automatically for this visitor.
    assert any(r["session_id"] == at.session_state["session_id"] for r in db.list_records())


def test_staff_pages_require_sign_in_and_roles():
    import time

    from database import db

    at = _app()
    at.switch_page("app_pages/records.py").run()
    assert not at.exception, at.exception
    assert not any(b.label.startswith("Download PDF") for b in at.button)  # not signed in
    clinician = {"id": 99, "username": "clin", "display_name": "Clin", "role": "clinician", "_seen": time.time()}
    at.session_state["staff"] = clinician
    at.run()
    assert not at.exception, at.exception
    at.switch_page("app_pages/validation.py").run()
    assert not at.exception, at.exception
    at.switch_page("app_pages/admin.py").run()  # clinician may not open admin
    assert any("cannot open this page" in e.value for e in at.error)
    at.session_state["staff"] = {**clinician, "role": "admin", "_seen": time.time()}
    at.run()
    assert not at.exception, at.exception
    assert db.staff_count() >= 0


def test_staff_session_times_out():
    from components.staff_auth import STAFF_IDLE_MINUTES

    at = _app()
    at.session_state["staff"] = {"id": 1, "username": "a", "display_name": "A", "role": "admin",
                                 "_seen": 0}  # long ago
    at.switch_page("app_pages/admin.py").run()
    assert not at.exception, at.exception
    assert any("timed out" in w.value for w in at.warning)
    assert STAFF_IDLE_MINUTES == 30


def test_contrast_flow_records_result():
    at = _ready("contrast")
    _click(at, "Start contrast test")
    for _ in range(3):  # pass the first level, then fail the second
        _click(at, at.session_state["cs_test"].current_letter)
    for _ in range(2):
        _click(at, "Can't see")
    res = at.session_state["results"]["contrast"]["both"]
    assert res["logcs"] == pytest.approx(0.0)


def test_calibration_save():
    at = _app()
    at.switch_page("app_pages/calibration.py").run()
    at.slider(key="cal_width").set_value(400.0).run()
    _click(at, "Save calibration")
    assert at.session_state["calibration"]["px_per_mm"] == pytest.approx(400 / 85.6)


def test_results_page_with_data_shows_sections():
    at = _app()
    at.session_state["results"] = {
        "astigmatism": {"right": {"status": "possible_astigmatism", "summary": "Lines along 12-6 o'clock looked darker.",
                                  "meridians": [90], "darker_hours": [12, 6]}}
    }
    at.switch_page("app_pages/results.py").run()
    assert not at.exception
    assert any("Astigmatism" in m.value for m in at.markdown)


def test_register_and_login_flow():
    at = _app()
    at.switch_page("app_pages/register.py").run()
    at.text_input[0].input("tester_1")
    at.text_input[1].input("Tester")
    at.text_input[3].input("password123")
    at.text_input[4].input("password123")
    at.checkbox[0].check()
    at.checkbox[1].check()
    next(b for b in at.button if b.label == "Create account").click().run()
    assert not at.exception, at.exception
    assert at.session_state["user"]["username"] == "tester_1"

    at2 = _app()
    at2.switch_page("app_pages/login.py").run()
    at2.text_input[0].input("tester_1")
    at2.text_input[1].input("password123")
    next(b for b in at2.button if b.label == "Log in").click().run()
    assert not at2.exception, at2.exception
    assert at2.session_state["user"]["display_name"] == "Tester"


def test_near_vision_flow_records_result():
    at = _ready("near_vision")
    _click(at, "Start reading test")
    for _ in range(8):  # N48 .. N8 read easily
        _click(at, "I read it easily")
    _click(at, "Cannot read it")  # N6
    res = at.session_state["results"]["near_vision"]["both"]
    assert res["n_size"] == 8


def test_results_page_offers_pdf():
    at = _app()
    at.session_state["results"] = {
        "contrast": {"both": {"eye": "both", "logcs": 1.8, "nominal_logcs": 1.8, "category": "Within typical range",
                              "meaning": "", "ceiling_reached": False, "screen_limit_logcs": 2.0, "correct": 30,
                              "presented": 31}}
    }
    at.switch_page("app_pages/results.py").run()
    assert not at.exception, at.exception
    assert any(s.value == "Investigation results" for s in at.subheader)


def test_visual_acuity_ai_adaptive_flow():
    at = _ready("visual_acuity")
    at.segmented_control(key="va_presentation").set_value("adaptive").run()
    _click(at, "I'm 3 m away")
    test = at.session_state["va_test"]
    while not test.finished:
        _click(at, test.current_direction.title())
        test = at.session_state["va_test"]
    res = at.session_state["results"]["visual_acuity"]["right"]
    assert res["method"].startswith("Bayesian") and len(res["ci95"]) == 2
    assert res["logmar"] <= 0.0
    assert any("AI confidence" in m.value for m in at.markdown)


def test_patient_intake_reads_free_text_with_nlp():
    at = _app()
    at.switch_page("app_pages/patient.py").run()
    # Form widgets: set values, then submit in one run.
    at.text_area(key="intake_symptom_text").set_value("Suddenly a dark curtain over my left eye, no pain")
    at.checkbox[0].check()
    _click(at, "Save patient record")
    p = at.session_state["patient"]
    assert p["symptom_ai"]["triage"] == "emergency"
    assert "Eye pain" in p["symptom_ai"]["negated"]
    assert any("Triage: EMERGENCY" in e.value for e in at.error)


def test_ai_lab_buttons_work():
    at = _app(timeout=300)  # trains three models: 1-2 minutes on a slow laptop
    at.switch_page("app_pages/ai_lab.py").run()
    _click(at, "Run benchmark (150 virtual patients)")
    assert any("Error reduction" == m.label for m in at.metric)
    _click(at, "Run demo training (200 virtual patients)")
    assert not at.exception, at.exception
