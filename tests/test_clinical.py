"""Tests for the clinical additions: pinhole, near vision, patient intake, lab rows and PDF report."""

from datetime import date

import pytest

from models import near_vision as nv
from models.lab import lab_rows
from models.patient import Patient, risk_notes
from models.visual_acuity import LOGMAR_LEVELS, AcuityTest, pinhole_interpretation, result_key
from utils.pdf_report import build_pdf


def _va(until, **kw):
    t = AcuityTest(kw.pop("eye", "right"), 3.0, 4.0, "Unaided (sc)", LOGMAR_LEVELS, seed=1, **kw)
    while not t.finished:
        t.answer(t.current_direction if t.current_logmar >= until - 1e-9 else "unsure")
    return t.result()


def test_pinhole_rule():
    unaided, ph = _va(0.5), _va(0.2, pinhole=True)
    assert ph["pinhole"] is True
    assert "refractive" in pinhole_interpretation(unaided, ph)
    assert "did not improve" in pinhole_interpretation(_va(0.5), _va(0.5, pinhole=True))
    assert result_key("left", True) == "left_pinhole" and result_key("both", False) == "both"


def test_near_vision_sizes_and_scoring():
    assert nv.font_px(8, 4.0) == pytest.approx(8 * 0.3528 * 4.0)
    assert nv.m_units(8) == 1.0 and nv.logmar_at_40cm(8) == pytest.approx(0.4, abs=0.01)
    t = nv.NearTest("both", "Unaided")
    for r in ["easy"] * 8 + ["difficult"]:
        t.answer(r)
    t.answer("cannot")
    r = t.result()
    assert r["n_size"] == 8 and r["n_with_difficulty"] == 6 and r["category"] == "Adequate"
    assert nv.classify(5)[0] == "Within typical range"
    assert set(nv.PASSAGES) == set(nv.N_SIZES)


def test_patient_model_and_risks():
    p = Patient("Ann Lee", date(1960, 1, 1), "Female", medical_history=["Diabetes"],
                symptoms=["Flashes or new floaters"], family_history=["Glaucoma"])
    d = p.to_dict()
    assert d["age"] >= 60 and d["patient_id"].startswith("EN-")
    assert Patient.from_dict(d).patient_id() == p.patient_id()
    notes = " ".join(risk_notes(d))
    assert "diabetic" in notes and "Glaucoma" in notes and "urgent" in notes


def test_lab_rows_flags():
    rows = lab_rows({"visual_acuity": {"right": _va(0.0), "left": _va(0.5, eye="left")},
                     "near_vision": {"both": {"n_size": 10, "distance_cm": 40}}})
    flags = {(r["eye"], r["test"].split(" —")[0]): r["flag"] for r in rows}
    assert flags[("RE (OD)", "Distance visual acuity")] == "N"
    assert flags[("LE (OS)", "Distance visual acuity")] == "A"
    assert any(r["test"].startswith("Near") and r["flag"] == "A" for r in rows)


def test_pdf_report_builds():
    payload = {"id": "abc123", "created_at": "2026-12-27T10:00:00+00:00",
               "results": {"visual_acuity": {"right": _va(0.1)},
                           "patient": Patient("Test Person", date(1990, 5, 1)).to_dict()}}
    pdf = build_pdf(payload, {"px_per_mm": 3.8})
    assert pdf.startswith(b"%PDF") and len(pdf) > 5000
    empty = build_pdf({"id": "x", "created_at": "2026-12-27T10:00:00+00:00", "results": {}})
    assert empty.startswith(b"%PDF")


def test_acuity_undo_restores_position():
    t = AcuityTest("right", 3.0, 4.0, "x", LOGMAR_LEVELS, seed=5)
    for _ in range(6):  # finish line 1, one into line 2
        t.answer(t.current_direction)
    assert (t.line_index, t.letter_index) == (1, 1)
    assert t.undo() and (t.line_index, t.letter_index) == (1, 0) and t.total_correct == 5
    assert t.undo() and (t.line_index, t.letter_index) == (0, 4)
    t2 = AcuityTest("left", 3.0, 4.0, "x", LOGMAR_LEVELS, seed=6)
    assert t2.undo() is False


def test_question_sets_do_not_repeat_within_25(tmp_path):
    from database import db
    from models.colour_vision import plate_set
    from models.contrast import ContrastTest
    from models.near_vision import passages

    path = tmp_path / "rot.db"
    seen = [db.next_variant("colour_vision", db_path=path) for _ in range(26)]
    assert seen[:25] == list(range(25)) and seen[25] == 0  # 25 different sets, then repeat
    assert len({tuple(p.answer for p in plate_set(v)) for v in range(25)}) == 25
    assert len({tuple(passages(v).values()) for v in range(25)}) == 25
    va = {tuple(map(tuple, AcuityTest("right", 3, 4, "x", LOGMAR_LEVELS, variant=v).orientations)) for v in range(25)}
    assert len(va) == 25
    cs = {tuple(map(tuple, ContrastTest("both", variant=v).letters)) for v in range(25)}
    assert len(cs) == 25


def test_patient_records_upsert(tmp_path):
    from database import db

    path = tmp_path / "rec.db"
    p1 = {"summary": "a", "results": {"contrast": {"both": {}}, "patient": {"full_name": "Ann", "patient_id": "EN-1"}}}
    n1 = db.upsert_record("s1", p1, db_path=path)
    n1b = db.upsert_record("s1", {**p1, "summary": "b"}, db_path=path)  # same session updates, no duplicate
    n2 = db.upsert_record("s2", {"summary": "c", "results": {}}, db_path=path)
    recs = db.list_records(db_path=path)
    assert n1 == n1b == 1 and n2 == 2 and len(recs) == 2
    assert next(r for r in recs if r["session_id"] == "s1")["summary"] == "b"
    db.set_staff_password("staffpass1", db_path=path)
    assert db.check_staff_password("staffpass1", db_path=path) and not db.check_staff_password("x", db_path=path)
    db.delete_record("s1", db_path=path)
    assert len(db.list_records(db_path=path)) == 1
