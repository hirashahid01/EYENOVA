"""Tests for the AI modules: Bayesian adaptive testing, clinical NLP, ML referral model, OpenCV check."""

import math
import warnings

import numpy as np
import pytest

from ai import nlp, quest, referral_model, vision_check
from ai.features import FEATURE_NAMES, extract
from ai.nlp_eval import HELD_OUT, evaluate, evaluate_set

LEVELS = [round(1.0 - 0.1 * i, 1) for i in range(12)]


# --- QUEST+ ------------------------------------------------------------------------------------------
def test_psychometric_function_limits():
    assert quest.p_correct(-5.0, 0.3, 0.05) == pytest.approx(quest.GUESS, abs=1e-6)
    assert quest.p_correct(5.0, 0.3, 0.05) == pytest.approx(1 - quest.LAPSE, abs=1e-6)
    mid = quest.GUESS + (1 - quest.GUESS - quest.LAPSE) / 2
    assert quest.p_correct(0.3, 0.3, 0.05) == pytest.approx(mid)


def test_posterior_moves_toward_answers():
    q = quest.QuestPlus(quest.stimulus_grid(LEVELS))
    start = q.mean()
    for _ in range(6):
        q.update(0.0, True)          # reads small letters -> better acuity (lower logMAR)
    assert q.mean() < start
    assert abs(q.threshold_marginal().sum() - 1) < 1e-9


@pytest.mark.parametrize("true_t", [-0.05, 0.2, 0.6])
def test_adaptive_test_converges(true_t):
    errs = [quest.run_simulation(true_t, LEVELS, seed=s).q.mean() - true_t for s in range(15)]
    assert abs(np.mean(errs)) < 0.06
    assert math.sqrt(np.mean(np.square(errs))) < 0.10


def test_adaptive_beats_chart_in_benchmark():
    b = quest.benchmark(LEVELS, n=40, seed=3)
    assert b["quest_rmse"] < b["chart_rmse"]
    assert b["quest_trials"] < b["chart_trials"]


def test_adaptive_test_result_and_undo():
    t = quest.AdaptiveAcuityTest(eye="left", distance_m=3, px_per_mm=4, correction="sc", levels=LEVELS, variant=2)
    first = (t.current_logmar, t.current_direction)
    t.answer(t.current_direction)
    assert t.undo() and (t.current_logmar, t.current_direction) == first
    while not t.finished:
        t.answer(t.current_direction)
    r = t.result()
    assert quest.MIN_TRIALS <= r["presented"] <= quest.MAX_TRIALS
    assert r["ci95"][0] <= r["logmar"] <= r["ci95"][1] + 0.1
    assert r["method"].startswith("Bayesian") and r["question_set"] == 3
    for key in ("snellen_metric", "decimal", "category", "ceiling_reached", "worse_than_chart"):
        assert key in r


# --- NLP -----------------------------------------------------------------------------------------
def test_nlp_negation_and_triage():
    a = nlp.analyse("Suddenly I see flashes and floaters in my right eye, no pain")
    assert {f.concept for f in a.present} == {"flashes", "floaters"}
    assert {f.concept for f in a.negated} == {"pain"}
    assert a.triage == "emergency" and a.laterality == "right" and a.onset == "sudden"


def test_nlp_spelling_duration_and_context():
    a = nlp.analyse("dark curtian over my left eye")
    assert a.corrected_words == {"curtian": "curtain"} and a.triage == "emergency"
    b = nlp.analyse("Reading is blurry for 2 years")
    assert [f.concept for f in b.present] == ["blur_near"] and b.duration_days == 730
    assert nlp.analyse("").triage == "none"
    assert "right" not in nlp.analyse("my right eye is dry").corrected_words


def test_nlp_intake_mapping():
    a = nlp.analyse("eyes are dry and I get headaches, lines look wavy")
    assert set(a.intake_symptoms()) == {"Dry, gritty or burning eyes", "Eye strain or headaches",
                                        "Distorted or wavy vision"}


def test_nlp_evaluation_sets():
    dev, held = evaluate(), evaluate_set(HELD_OUT)
    assert dev["f1"] >= 0.95 and dev["triage_accuracy"] >= 0.9
    assert held["f1"] >= 0.8 and held["negation_accuracy"] >= 0.9   # honest generalisation floor


# --- features + ML -----------------------------------------------------------------------------------
def _payload(right=0.1, left=0.5):
    return {"results": {"visual_acuity": {"right": {"logmar": right}, "left": {"logmar": left}},
                        "amsler": {"right": {"status": "abnormality_reported"}},
                        "patient": {"age": 66, "medical_history": ["Diabetes"], "symptoms": [],
                                    "symptom_text": "flashes since today"}},
            "calibration": {"px_per_mm": 4.0}}


def test_feature_extraction():
    f = extract(_payload())
    assert list(f) == FEATURE_NAMES
    assert f["va_worse"] == 0.5 and f["va_better"] == 0.1 and f["va_diff"] == pytest.approx(0.4)
    assert f["amsler_abnormal"] == 1 and f["diabetes"] == 1 and f["nlp_triage"] >= 2
    assert math.isnan(f["contrast_worse"])          # test not done -> missing, not zero


def test_model_refuses_too_little_data():
    X, y = referral_model.simulated_dataset(20)
    assert not referral_model.readiness(y)["ready"]
    with pytest.raises(ValueError):
        referral_model.train(X, y)


def test_model_trains_calibrates_explains_and_persists(tmp_path):
    X, y = referral_model.simulated_dataset(160, seed=4)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        bundle = referral_model.train(X, y, force=True)
    card = bundle["card"]
    assert set(card["cv_results"]) == {"Logistic regression", "Random forest", "Gradient boosting"}
    assert card["cv_results"][card["algorithm"]]["roc_auc"] > 0.75
    assert card["synthetic"] is True
    path = referral_model.save(bundle, tmp_path / "m.joblib")
    loaded = referral_model.load(path)
    high = referral_model.predict(loaded, _payload(0.1, 0.9))
    low = referral_model.predict(loaded, {"results": {"visual_acuity": {"right": {"logmar": 0.0},
                                                                        "left": {"logmar": 0.0}}}})
    assert 0 <= low["probability"] < high["probability"] <= 1
    assert high["effects"] and high["effects"][0]["feature"] in FEATURE_NAMES
    assert (tmp_path / "m.json").exists()


def test_model_trains_from_database_labels():
    from database import db

    assert referral_model.dataset_from_db()[0].shape[1] == len(FEATURE_NAMES)
    db.upsert_record("ml-case-1", _payload())
    db.save_validation("ml-case-1", "dr test", {"refer": True})
    X, y, ids = referral_model.dataset_from_db()
    assert "ml-case-1" in ids and y[ids.index("ml-case-1")] == 1
    db.delete_record("ml-case-1")     # keep the shared test database clean for the UI tests


# --- OpenCV -------------------------------------------------------------------------------------------
def test_vision_check_dark_room_and_face():
    import cv2

    dark = vision_check.analyse_frame(np.full((480, 640, 3), 15, np.uint8))
    assert not dark["ok"] and not next(c for c in dark["checks"] if c["check"] == "Room lighting")["ok"]
    img = np.full((480, 640, 3), 200, np.uint8)
    cv2.ellipse(img, (320, 240), (90, 120), 0, 0, 360, (140, 170, 220), -1)
    noise = np.random.default_rng(0).integers(0, 40, img.shape, dtype=np.uint8)
    img = cv2.add(img, noise)
    m = vision_check.analyse_frame(img)
    if m["detector"].startswith("Skin"):
        assert m["faces"] == 1 and m["face_offset_pct"] < 5
    ok, buf = cv2.imencode(".jpg", img)
    assert vision_check.decode(buf.tobytes()).shape == img.shape
    with pytest.raises(ValueError):
        vision_check.decode(b"not an image")
