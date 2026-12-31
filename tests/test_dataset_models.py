"""Public datasets, models trained on them, and the pre-trained models."""

import json

import numpy as np
import pytest

from ai import dataset_models as dm
from ai import nlp, semantic, semantic_eval, vision_check
from tests.test_app import _app, _click, _ready

ADULT = {"age": 25, "sex": "Female", "correction": "None", "medical_history": [], "ocular_history": []}


def va(logmar, correction="Unaided (sc)"):
    return {"logmar": logmar, "correction": correction}


def test_downloaded_files_match_their_fingerprints():
    from scripts.download_datasets import FILES, MANIFEST, ROOT, sha256

    manifest = json.loads(MANIFEST.read_text("utf-8"))
    assert set(manifest) == set(FILES)
    for rel, info in manifest.items():
        assert sha256(ROOT / rel) == info["sha256"], rel


def test_nhanes_loading_and_no_person_in_both_sets():
    train, test = dm.load_nhanes("D"), dm.load_nhanes("E")
    assert not set(train.person) & set(test.person)
    r = dm.metrics()["refraction"]
    assert (len(train), len(test)) == (r["train"]["eyes"], r["test"]["eyes"])
    for d in (train, test):
        assert d.age.min() >= dm.MIN_AGE and d.se.abs().max() < 30 and (d.cyl >= 0).all() and d.logmar.notna().all()
        assert d.groupby("person").size().max() <= 2


def test_child_data_matches_the_published_study():
    df = dm.load_child()
    assert len(df) == 618 and df.myopic.sum() == 81 and df.age.between(*dm.CHILD_AGES).all()


def test_models_beat_their_baselines_on_unseen_people():
    m = dm.metrics()
    r = m["refraction"]
    assert r["myopia"]["test"]["roc_auc"] > 0.85 and r["astigmatism"]["test"]["roc_auc"] > 0.70
    assert r["power"]["test"]["mae"] < r["power"]["baseline_test"]["mae"]
    assert 0.75 <= r["power"]["range_covers"] <= 0.87
    assert m["child"]["test"]["roc_auc"] > 0.5


def test_prediction_is_sensible():
    ps = [dm.predict_refraction(v, 25) for v in (0.0, 0.2, 0.5, 1.0)]
    assert ps[0]["p_myopia"] < 0.1 < 0.4 < ps[2]["p_myopia"]
    assert ps[0]["power"] > ps[2]["power"]
    assert all(p["power_low"] <= p["power"] <= p["power_high"] for p in ps)
    assert dm.predict_refraction(0.5, 8) is None  # too young for this model
    assert dm.to_survey_line(0.0) == 0.0 and dm.to_survey_line(0.36) == dm.LINES[4] and dm.to_survey_line(1.4) == 1.3


@pytest.mark.parametrize("results,patient,reason", [
    ({}, ADULT, "without glasses"),
    ({"visual_acuity": {"right": va(0.3, "Glasses (cc)")}}, ADULT, "without glasses"),
    ({"visual_acuity": {"right": va(0.3)}}, None, "date of birth"),
    ({"visual_acuity": {"right": va(0.3)}}, {**ADULT, "age": 9}, "ages 12"),
    ({"visual_acuity": {"right": va(0.3)}}, {**ADULT, "ocular_history": ["Cataract"]}, "Cataract"),
])
def test_no_prediction_outside_the_training_population(results, patient, reason):
    out = dm.refraction_from_session(results, patient)
    assert out["eyes"] == {} and reason in out["reason"]


def test_prediction_reaches_every_result_page_and_the_pdf():
    from utils.pdf_report import build_pdf

    results = {"visual_acuity": {e: {**va(0.5), "snellen_metric": "6/19", "snellen_imperial": "20/63", "category": "x", "meaning": "",
                                     "ceiling_reached": False, "worse_than_chart": False, "distance_m": 3.0, "eye": e, "pinhole": False,
                                     "correct": 9, "presented": 12} for e in ("right", "left")}}
    out = dm.refraction_from_session(results, ADULT)
    assert set(out["eyes"]) == {"right", "left"} and "chance of short sight" in dm.describe("right", out["eyes"]["right"])
    patient = {**ADULT, "patient_id": "EN-1"}
    assert build_pdf({"id": "abcdef", "results": {**results, "patient": patient}}, None).startswith(b"%PDF")
    at = _app()
    at.session_state["results"], at.session_state["patient"] = results, patient
    at.switch_page("app_pages/results.py").run()
    assert not at.exception and any(m.label == "Chance of short sight" for m in at.metric)
    at.switch_page("app_pages/analysis.py").run()
    _click(at, "Run analysis")
    assert any("chance of short sight" in v for v in at.session_state["analysis_outputs"].values())


def test_child_page_flow():
    at = _ready("child_myopia")
    before = dict(at.session_state["results"])
    _click(at, "Estimate risk group")
    assert any("risk group" in s.value for s in at.subheader)
    assert at.session_state["results"] == before  # a child's answers are not stored


@pytest.mark.parametrize("pick", ["Short sight", "Astigmatism", "Power range", "Child myopia"])
def test_ai_lab_shows_the_results(pick):
    at = _app()
    at.switch_page("app_pages/ai_lab.py").run()
    at.segmented_control(key="lab_trained_pick").set_value(pick).run()
    assert not at.exception, at.exception


# --- pre-trained models ---------------------------------------------------------------------------------------
def test_minilm_helps_and_respects_the_rules():
    r = semantic_eval.compare(semantic_eval.TEST)
    assert r["with_minilm"]["recall"] > r["rules"]["recall"] and r["with_minilm"]["precision"] >= 0.8
    text = "Reading is blurry for 2 years, no pain"  # fully understood by the rules: nothing is added
    assert semantic.analyse(text).to_dict() == nlp.analyse(text).to_dict()
    assert not semantic.analyse("there is no throbbing in my eyeball").present


def test_minilm_can_raise_the_urgency():
    text = "part of my view is covered by something black"
    assert nlp.analyse(text).triage == "none" and semantic.analyse(text).triage == "emergency"


def test_reader_still_works_without_the_model(monkeypatch):
    monkeypatch.setattr(semantic, "available", lambda: False)
    assert semantic.analyse("my eye hurts").triage == "urgent"


def drawn_face():
    import cv2

    g = np.full((480, 640, 3), (160, 155, 145), np.uint8)

    def el(x, y, a, b, c):
        cv2.ellipse(g, (x, y), (a, b), 0, 0, 360, c, -1, cv2.LINE_AA)

    el(320, 215, 118, 150, (23, 31, 46))
    el(320, 240, 98, 132, (140, 180, 225))
    for x in (280, 360):
        el(x, 217, 21, 10, (251, 251, 251))
        el(x, 217, 9, 9, (34, 50, 74))
        cv2.ellipse(g, (x, 196), (24, 8), 0, 180, 360, (28, 39, 58), 6)
    cv2.line(g, (314, 222), (302, 272), (85, 115, 168), 4)
    cv2.line(g, (302, 272), (338, 272), (85, 115, 168), 4)
    el(320, 312, 32, 9, (86, 90, 178))
    return g


def test_yunet_finds_a_face_but_not_skin_coloured_walls():
    faces, method = vision_check.detect_faces(drawn_face())
    assert "YuNet" in method and len(faces) == 1 and abs(faces[0][0] + faces[0][2] / 2 - 320) < 25
    wall = np.full((480, 640, 3), 150, np.uint8)
    wall[100:380, 200:440] = (110, 150, 205)  # a skin-coloured poster
    assert vision_check.detect_faces(wall)[0] == []
    assert len(vision_check._skin_faces(wall)) == 1  # the old method was fooled by it
