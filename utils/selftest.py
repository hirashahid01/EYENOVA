"""System check: runs every EyeNova function on known input and compares the answer with the expected one.

Used by the System check page and by ``python scripts/system_check.py``. All data is made up and all database work
happens in a temporary file, so patient records are never read or changed.
"""

from __future__ import annotations

import os
import tempfile
import time
from pathlib import Path
from typing import Callable

CHECKS: list[tuple[str, str, Callable[[], str]]] = []


def check(area: str, name: str):
    def wrap(fn: Callable[[], str]):
        CHECKS.append((area, name, fn))
        return fn
    return wrap


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


# --- set-up ------------------------------------------------------------------------------------------
@check("Set-up", "Libraries")
def _libraries() -> str:
    from importlib.metadata import version

    return ", ".join(f"{p} {version(p)}" for p in ("streamlit", "numpy", "opencv-python-headless", "scikit-learn", "reportlab"))


@check("Set-up", "All pages")
def _pages() -> str:
    from config.settings import ROOT_DIR

    files = sorted((ROOT_DIR / "app_pages").glob("*.py"))
    for f in files:
        compile(f.read_text(encoding="utf-8"), str(f), "exec")
    app = (ROOT_DIR / "app.py").read_text(encoding="utf-8")
    missing = [f.stem for f in files if f'P("{f.stem}"' not in app]
    expect(not missing, f"not in the menu: {', '.join(missing)}")
    return f"{len(files)} pages load and are in the menu"


@check("Set-up", "Data folder")
def _data_folder() -> str:
    from config.settings import DB_PATH

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=DB_PATH.parent) as f:
        f.write(b"ok")
    return "can be written"


# --- eye tests ------------------------------------------------------------------------------------------
@check("Eye tests", "Screen calibration")
def _calibration() -> str:
    from models.calibration import calibrate_from_card

    expect(abs(calibrate_from_card(342.4).px_per_mm - 4.0) < 1e-6, "wrong pixels per mm")
    return "342.4 px card = 4.000 px/mm"


@check("Eye tests", "Visual acuity")
def _acuity() -> str:
    from models.visual_acuity import AcuityTest, measurable_levels

    def run(limit: float) -> float:
        t = AcuityTest("right", 3.0, 4.0, "x", measurable_levels(3.0, 4.0, 420), seed=1)
        while not t.finished:
            t.answer(t.current_direction if t.current_logmar >= limit else "unsure")
        return t.logmar_score()

    expect(run(-1) == -0.1 and abs(run(0.5) - 0.5) < 0.01, "wrong score")
    return "sharp eye -0.10, blurred eye 0.50 logMAR"


@check("Eye tests", "AI adaptive acuity")
def _quest() -> str:
    from ai.quest import AdaptiveAcuityTest
    from models.visual_acuity import LOGMAR_LEVELS

    t = AdaptiveAcuityTest("right", 3.0, 4.0, "x", LOGMAR_LEVELS, seed=3)
    while not t.finished:
        t.answer(t.current_direction if t.current_logmar >= 0.4 else "unsure")
    got = t.result()["logmar"]
    expect(abs(got - 0.4) <= 0.1, f"expected about 0.40, got {got}")
    return f"true 0.40, measured {got:.2f} logMAR"


@check("Eye tests", "Near vision")
def _near() -> str:
    from models.near_vision import N_SIZES, font_px, passages

    sizes = [font_px(n, 4.0) for n in N_SIZES]
    expect(sizes == sorted(sizes, reverse=True) and len(passages(0)) >= len(N_SIZES), "print sizes are wrong")
    return f"{len(N_SIZES)} print sizes, largest to smallest"


@check("Eye tests", "Colour vision")
def _colour() -> str:
    from models.colour_vision import evaluate, plate_set
    from utils.plates import generate_plate

    plates = plate_set(0)
    good = evaluate({p.plate_id: p.answer for p in plates}, plates)
    bad = evaluate({p.plate_id: p.answer if "control" in p.kind else "?" for p in plates}, plates)
    expect(good["status"] == "no_difficulty_detected" and bad["status"] == "possible_difficulty", "wrong classification")
    expect(generate_plate(plates[0].answer, plates[0].kind, plates[0].seed).std() > 5, "plate was not drawn")
    return "correct and missed plates classified properly"


@check("Eye tests", "Amsler grid")
def _amsler() -> str:
    from models.amsler import NORMAL_ANSWER, evaluate_eye

    expect(evaluate_eye(NORMAL_ANSWER)["status"] == "no_abnormality_reported", "normal answers were flagged")
    for q, normal in NORMAL_ANSWER.items():
        expect(evaluate_eye({**NORMAL_ANSWER, q: not normal})["status"] == "abnormality_reported", f"{q} was missed")
    return "normal and abnormal answers separated"


@check("Eye tests", "Astigmatism")
def _astigmatism() -> str:
    from models.astigmatism import evaluate

    expect(evaluate("equal", [])["status"] == "no_difference_reported"
           and evaluate("different", [12, 6])["status"] == "possible_astigmatism", "wrong classification")
    return "equal and darker lines separated"


@check("Eye tests", "Contrast (letters fade)")
def _contrast() -> str:
    from components.graphics import contrast_letter
    from models.contrast import build_levels

    greys = [lv["grey"] for lv in build_levels()]
    expect(greys == sorted(set(greys)) and greys[0] == 0 and greys[-1] > 250, "letters do not fade")
    expect(all(f"rgb({g},{g},{g}) !important" in contrast_letter("K", g, 90) for g in greys), "grey is overridden by the page style")
    return f"{len(greys)} levels, black to almost white"


@check("Eye tests", "Glasses number check")
def _glasses() -> str:
    from models.glasses_number import estimate, logmar_from_defocus

    a = {"logmar": logmar_from_defocus(2.5 - 1 / 3), "snellen_metric": "", "distance_m": 3.0}
    expect(estimate("right", a, "measured", 40)["number"] == 2.5 and estimate("right", a, "never")["number"] is None,
           "wrong estimate")
    return "virtual -2.50 eye measured as -2.50"


# --- AI -------------------------------------------------------------------------------------------------------
@check("AI", "Camera photo check (OpenCV)")
def _vision() -> str:
    import cv2
    import numpy as np

    from ai.vision_check import analyse_frame, decode

    def room_ok(img) -> bool:
        ok, png = cv2.imencode(".png", img)
        checks = analyse_frame(decode(png.tobytes()))["checks"]
        return bool(ok) and next(c["ok"] for c in checks if c["check"] == "Room lighting")

    expect(room_ok(np.full((480, 640, 3), 150, np.uint8)) and not room_ok(np.full((480, 640, 3), 10, np.uint8)),
           "lighting misjudged")
    return "bright and dark rooms separated"


@check("AI", "Face finder (YuNet, pre-trained)")
def _yunet() -> str:
    import numpy as np

    from ai.vision_check import detect_faces

    faces, method = detect_faces(np.full((480, 640, 3), 150, np.uint8))
    expect("YuNet" in method, "the pre-trained file is missing: run scripts/download_datasets.py")
    expect(not faces, "a face was found in an empty picture")
    return "model runs; empty room gives no face"


@check("AI", "Symptom meaning (MiniLM, pre-trained)")
def _minilm() -> str:
    from ai import semantic

    expect(semantic.available(), "the pre-trained files are missing: run scripts/download_datasets.py")
    found = {f.concept for f in semantic.analyse("there is a throbbing feeling in my eyeball").present}
    expect(found == {"pain"} and not semantic.analyse("I came for my yearly check").present, "wrong meaning")
    return "throbbing eyeball = eye pain, yearly check = nothing"


@check("AI", "Models trained on NHANES")
def _refraction() -> str:
    from ai.dataset_models import predict_refraction

    clear, blurred = predict_refraction(0.0, 25), predict_refraction(0.7, 25)
    expect(clear is not None, "not installed for this scikit-learn version: run scripts/train_models.py")
    expect(clear["p_myopia"] < 0.1 and blurred["p_myopia"] > 0.4 and blurred["power"] < clear["power"], "implausible prediction")
    return f"chance of short sight: clear eye {clear['p_myopia'] * 100:.0f}%, blurred eye {blurred['p_myopia'] * 100:.0f}%"


@check("AI", "AI assistant")
def _assistant() -> str:
    from ai.assistant import answer

    expect(answer("what does nearsighted mean").topic == "myopia" and answer("how do I cook rice").topic == "unknown", "wrong answer")
    expect(answer("a dark curtain came over my left eye today").urgent == "emergency", "an emergency was missed")
    return "answers, refuses off-topic questions, spots emergencies"


@check("AI", "Child myopia model")
def _child() -> str:
    from ai.dataset_models import CHILD_FEATURES, predict_child

    low = dict.fromkeys(CHILD_FEATURES, 0.0) | {"age": 6, "sporthr": 25}
    a, b = predict_child(low), predict_child(low | {"sporthr": 3, "readhr": 10, "mommy": 1, "dadmy": 1})
    expect(a is not None and b["score"] > a["score"], "implausible prediction")
    return "two short-sighted parents and little sport give a higher score"


@check("AI", "Symptom reader (NLP)")
def _nlp() -> str:
    from ai.nlp import analyse

    urgent, calm = analyse("Suddenly a dark curtain over my left eye"), analyse("my eyes feel a bit dry")
    expect(urgent.triage == "emergency" and calm.triage != "emergency", "wrong urgency")
    return "sudden curtain = emergency, dry eyes = not"


@check("AI", "Referral model input")
def _referral() -> str:
    from ai import referral_model

    X, y = referral_model.simulated_dataset(60, seed=1)
    expect(X.shape == (60, len(referral_model.FEATURE_NAMES)) and referral_model.readiness(y)["cases"] == 60, "wrong features")
    return f"{X.shape[1]} features ready; " + ("trained model loaded" if referral_model.load() else
                                               "no model trained yet (needs real cases)")


# --- results and data ----------------------------------------------------------------------------------------
@check("Results and data", "Report and PDF")
def _report() -> str:
    from models.lab import lab_rows
    from models.report import build_report
    from utils.pdf_report import build_pdf

    res = {"contrast": {"both": {"eye": "both", "logcs": 1.8, "nominal_logcs": 1.8, "category": "Within typical range",
                                 "meaning": "", "ceiling_reached": False, "screen_limit_logcs": 2.0, "correct": 30, "presented": 31}}}
    expect(lab_rows(res)[0]["flag"] == "N" and len(build_report(res)) == 1, "wrong results table")
    pdf = build_pdf({"id": "selftest", "results": res}, None)
    expect(pdf.startswith(b"%PDF") and len(pdf) > 2000, "PDF was not created")
    return f"PDF created ({len(pdf) // 1024} KB)"


@check("Results and data", "Accounts, records and encryption")
def _database() -> str:
    from database import db

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        path = Path(tmp) / "selftest.db"
        uid = db.create_user("selftest", "Self Test", "password123", db_path=path)
        expect((db.authenticate("selftest", "password123", db_path=path) or {}).get("id") == uid, "sign-in failed")
        expect(db.authenticate("selftest", "wrong", db_path=path) is None, "wrong password was accepted")
        db.upsert_record("s1", {"summary": "x", "results": {"patient": {"full_name": "Zed Selftest"}}}, db_path=path)
        expect(db.list_records(db_path=path)[0]["patient_name"] == "Zed Selftest", "record not readable")
        expect(b"Zed Selftest" not in path.read_bytes(), "patient name is not encrypted")
        expect(len(db.backup_bytes(db_path=path)) > 0, "backup is empty")
    return "sign-in, encrypted record and backup work"


def run_all(progress: Callable[[int, int, str], None] | None = None) -> list[dict]:
    """Run every check; a failure never stops the others."""
    out = []
    for i, (area, name, fn) in enumerate(CHECKS):
        if progress:
            progress(i, len(CHECKS), name)
        t = time.perf_counter()
        try:
            ok, detail = True, fn()
        except Exception as e:  # noqa: BLE001 - the point is to report any failure
            ok, detail = False, f"{type(e).__name__}: {e}"
        out.append({"area": area, "name": name, "ok": ok, "detail": detail, "seconds": round(time.perf_counter() - t, 2)})
    return out


def laptop_camera() -> dict:
    """Take one frame from the laptop camera with OpenCV, measure it and throw it away (nothing is saved)."""
    import cv2

    from ai.vision_check import analyse_frame, cover_closed

    cam = cv2.VideoCapture(0, cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY)
    try:
        if not cam.isOpened():
            return {"ok": False, "detail": "No camera could be opened. Close other camera apps and check Windows camera privacy settings."}
        frame = None
        for _ in range(15):  # the first frames are often black while exposure settles
            good, img = cam.read()
            frame = img if good else frame
        if frame is None:
            return {"ok": False, "detail": "The camera opened but sent no picture."}
        if cover_closed(frame):
            return {"ok": False, "detail": "The camera cover is closed. Slide the small switch at the camera above the screen to open it."}
        m = analyse_frame(frame)
        if m["contrast"] < 2:
            return {"ok": False, "detail": "The camera sends a blank picture. Its cover is probably closed: slide the small switch at the camera above the screen."}
        h, w = frame.shape[:2]
        return {"ok": True, "detail": f"{w}x{h} picture, brightness {m['brightness']:.0f}/100, faces found: {m['faces']}"}
    finally:
        cam.release()
